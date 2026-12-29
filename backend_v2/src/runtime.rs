//! Process startup and shutdown: bind sockets, spawn the simulation thread,
//! then start the network and dashboard tasks.

use std::collections::HashSet;
use std::net::Ipv4Addr;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::{Duration, Instant};

use anyhow::{Context, bail};
use tokio::net::TcpListener;

use crate::admin::{self, AdminState};
use crate::config::Config;
use crate::content::Catalogs;
use crate::content::combat::CombatCatalog;
use crate::content::items::ItemCatalog;
use crate::content::monsters::MonsterCatalog;
use crate::content::quests::{QuestCatalog, Refs};
use crate::content::regions;
use crate::content::roster::{self, Roster};
use crate::events::{Engine, Metrics};
use crate::game::models::inventory;
use crate::game::services::bootstrap;
use crate::game::services::gathering::GatheringWorld;
use crate::game::services::world::World;
use crate::protocol::net::{self, ConnectionRegistry};
use crate::sim::state::SimServices;
use crate::sim::{self, LiveStatus, Sim};
use crate::storage::Store;
use crate::storage::market::BlackMarket;

/// Facts about the running process that the dashboard reports.
pub struct RuntimeInfo {
    pub websocket_port: u16,
    pub dashboard_port: u16,
    pub database: PathBuf,
    pub started: Instant,
}

pub fn run() -> anyhow::Result<()> {
    let config = Arc::new(Config::from_args(std::env::args().skip(1))?);
    let maps = bootstrap::start(&config).context("preparing navigation maps")?;
    let mut world = World::new(maps, config.maps_dir.clone())
        .context("building the world from navigation maps")?;
    for region in regions::ALL {
        world
            .enable_npcs(
                region,
                &config.world_edits_dir,
                &config.data_dir,
                &config.content_dir,
            )
            .with_context(|| format!("loading NPCs for {region}"))?;
        world
            .enable_safe_zones(region, &config.world_edits_dir)
            .with_context(|| format!("loading safe zones for {region}"))?;
    }
    world
        .enable_teleports(&config.world_edits_dir)
        .context("loading teleports")?;
    let store =
        Arc::new(Store::open(config.db_path.clone()).context("opening the SQLite database")?);
    let items = Arc::new(
        ItemCatalog::load(
            config.content_file("inventory.json"),
            config.data_dir.join("crafting.json"),
            config.data_dir.join("equipment.json"),
        )
        .context("loading item catalogs")?,
    );
    let monsters = Arc::new(
        MonsterCatalog::load(&config.data_dir, &config.content_dir)
            .context("loading monster catalogs")?,
    );
    let roster = Roster::load(roster::default_path(&config.content_dir))
        .context("loading monster maps, tiers and gear")?;
    let combat = Arc::new(
        CombatCatalog::load(&config.data_dir)
            .context("loading combat catalogs")?
            .with_roster(roster, &monsters, &items)
            .context("dressing monsters")?,
    );
    let catalogs = Arc::new(Catalogs {
        combat,
        items,
        monsters,
        quests: Arc::new(
            QuestCatalog::load(
                config.quests_file.clone(),
                config.audio_dir.clone(),
                config.voice_source_dir.clone(),
            )
            .context("loading quest catalog")?,
        ),
    });
    let market = Arc::new(
        BlackMarket::load(store.clone(), &config.data_dir.join("black_market.json"))
            .context("loading the Black Market")?,
    );
    let recipes = inventory::market_types(&catalogs.items)
        .map_err(anyhow::Error::msg)
        .context("mapping market recipes")?;
    market
        .start_tracking(&recipes, |key, tier| {
            inventory::market_type(&catalogs.items, key, tier as i32)
                .expect("market item key is in the item catalog")
        })
        .context("starting Black Market tracking")?;
    let mut npc_refs = HashSet::new();
    for region in regions::ALL {
        if let Some(layout) = world.npcs(region) {
            for id in layout.known_ids() {
                npc_refs.insert(format!("{region}:{id}"));
            }
        }
    }
    catalogs
        .quests
        .validate_references(&Refs {
            npcs: npc_refs,
            items: catalogs.items.quest_item_keys().into_iter().collect(),
            monsters: catalogs.monsters.models().keys().cloned().collect(),
        })
        .context("validating quest references")?;
    let metrics = Arc::new(Metrics::new());
    let live = Arc::new(LiveStatus::new());
    live.start_dashboard_worker()
        .context("spawning the dashboard worker")?;
    let registry = Arc::new(ConnectionRegistry::new());

    let runtime = tokio::runtime::Builder::new_multi_thread()
        .worker_threads(2)
        .enable_all()
        .build()
        .context("building the tokio runtime")?;

    let (listener, admin_listener) = runtime.block_on(async {
        let listener = TcpListener::bind(config.listen)
            .await
            .with_context(|| format!("binding WebSocket listener on {}", config.listen))?;
        let admin_listener = bind_dashboard(config.dashboard_port).await?;
        Ok::<_, anyhow::Error>((listener, admin_listener))
    })?;

    let listener_address = listener.local_addr()?;
    let dashboard_port = admin_listener.local_addr()?.port();
    let runtime_info = Arc::new(RuntimeInfo {
        websocket_port: listener_address.port(),
        dashboard_port,
        database: config.db_path.clone(),
        started: Instant::now(),
    });

    let brood_ready = store.brood_ready().context("Cannot load brood cooldown")?;
    let mut gathering =
        GatheringWorld::load(&config.data_dir, &world).context("loading gathering resources")?;
    let (sim_handle, sim_input) = sim::run::channel();
    let mut sim = Sim::new(
        config.clone(),
        registry.clone(),
        live.clone(),
        world,
        catalogs.clone(),
        sim_handle.clone(),
        SimServices {
            store: store.clone(),
            market: market.clone(),
        },
    );
    let mut bot_key = None;
    if let Some(file) = &config.bot_key_file {
        bot_key = Some(crate::security::bot_key::load(file).context("loading the bot key")?);
        sim.bot_key = bot_key.clone();
        println!("Bots may sign in with the key in {}", file.display());
    }
    sim.combat.raid.ready_ms = brood_ready;
    sim.music = crate::game::models::music::Music::load(
        &config.data_dir.join("music.json"),
        &config.world_edits_dir,
    )
    .context("loading the music of the maps")?;
    sim.monsters = crate::game::services::population::MonsterPopulation::with_editor(
        &sim.world,
        &sim.catalogs.monsters,
        &config.world_edits_dir,
    )
    .context("loading monster populations")?;
    for region in regions::ALL {
        // Both editors refuse this, so only a hand-edited file gets here.
        if let Some(message) = sim
            .monsters
            .safe_conflict(region, sim.world.safe_zones(region))
        {
            eprintln!("[world] {region}: {message}");
        }
    }
    gathering
        .enable_editor(&config.world_edits_dir, &sim.world, &sim.monsters)
        .context("loading resource layouts")?;
    for region in regions::ALL {
        sim.monsters
            .place_chests(region, gathering.chests(region));
        sim.monsters
            .set_rings(region, sim.world.teleports().ring_spots(region));
    }
    sim.gathering = gathering;
    let editor_regions = sim.monsters.editor_regions();
    let engine = Engine::new(metrics.clone());
    let sim_thread = std::thread::Builder::new()
        .name("simulation".to_string())
        .spawn(move || sim::run::run(sim, engine, sim_input))
        .context("spawning the simulation thread")?;

    metrics.start();

    let admin_state = AdminState {
        config: config.clone(),
        store: store.clone(),
        metrics: metrics.clone(),
        market: market.clone(),
        live: live.clone(),
        catalogs: catalogs.clone(),
        registry: registry.clone(),
        sim: sim_handle.clone(),
        runtime: runtime_info,
        editor_regions,
        preview: Arc::new(std::sync::Mutex::new(
            crate::admin::preview::WorldPreview::default(),
        )),
        leaderboard: Default::default(),
        bot_key: bot_key.clone(),
        bot_program: Default::default(),
    };
    let stock_task = runtime.spawn(admin::resources::keep_stock(
        store.clone(),
        catalogs.items.clone(),
    ));
    let net_task = runtime.spawn(net::serve(listener, sim_handle.clone(), registry));
    let admin_task = runtime.spawn(admin::serve(admin_listener, admin_state));

    println!("MMO3D backend listening on ws://{listener_address}");
    println!("Dashboard: http://localhost:{dashboard_port}/admin");
    println!("Database: {}", config.db_path.display());

    runtime.block_on(shutdown_signal());
    println!("Shutting down");
    net_task.abort();
    admin_task.abort();
    stock_task.abort();
    sim_handle.shutdown();
    if sim_thread.join().is_err() {
        eprintln!("[sim] simulation thread panicked");
    }
    metrics.stop();
    runtime.shutdown_timeout(Duration::from_millis(500));
    Ok(())
}

async fn bind_dashboard(port: u16) -> anyhow::Result<TcpListener> {
    let last = port.saturating_add(10);
    let mut last_error = None;
    for candidate in port..=last {
        match TcpListener::bind((Ipv4Addr::LOCALHOST, candidate)).await {
            Ok(listener) => return Ok(listener),
            Err(error) => last_error = Some(error),
        }
    }
    match last_error {
        Some(error) => Err(error).context("No local dashboard port is available."),
        None => bail!("No local dashboard port is available."),
    }
}

async fn shutdown_signal() {
    #[cfg(unix)]
    {
        use tokio::signal::unix::{SignalKind, signal};
        match signal(SignalKind::terminate()) {
            Ok(mut terminate) => {
                tokio::select! {
                    _ = tokio::signal::ctrl_c() => {}
                    _ = terminate.recv() => {}
                }
            }
            Err(_) => {
                let _ = tokio::signal::ctrl_c().await;
            }
        }
    }
    #[cfg(not(unix))]
    {
        let _ = tokio::signal::ctrl_c().await;
    }
}
