//! What makes one bot behave differently from the next. Traits come from the
//! name, so a bot stays itself after a restart; its choices do not.

use std::time::Duration;

use rand::rngs::StdRng;
use rand::{Rng, SeedableRng};

/// Number of options for each part of a hero's look, four bits each.
const LOOKS: [u32; 8] = [3, 4, 5, 6, 5, 8, 5, 5];

#[derive(Debug, Clone)]
pub struct Persona {
    pub look: i32,
    /// Multiplies every hesitation. Quick bots are near 0.6, slow ones 1.8.
    pace: f64,
    /// Chance of a break after a piece of work.
    pub idleness: f64,
    /// Chance of a detour on a long walk.
    pub wander: f64,
    /// How strongly it prefers nearby trees, in metres.
    pub range: f64,
    /// Share of its health at which it stops fighting and runs.
    pub caution: f64,
    /// How much it likes to bring home, before the daily mood.
    pub load: i32,
    /// Picks its favourite weapon and armour.
    pub taste: u64,
    /// Pieces a trader collects before it walks to the Black Market, and how
    /// broad a crafter's assortment is.
    pub haul: usize,
    /// Favourite refinery, 0 to 2.
    pub station: usize,
    /// Scales its first asking price.
    pub greed: f64,
}

/// FNV-1a. The standard hasher may change between Rust versions.
fn seed(name: &str) -> u64 {
    name.bytes().fold(0xcbf2_9ce4_8422_2325, |hash, byte| {
        (hash ^ u64::from(byte)).wrapping_mul(0x0100_0000_01b3)
    })
}

impl Persona {
    pub fn new(name: &str) -> Self {
        let mut random = StdRng::seed_from_u64(seed(name));
        let look = LOOKS
            .iter()
            .rev()
            .fold(0, |look, count| look << 4 | random.random_range(0..*count));
        Self {
            look: look as i32,
            pace: random.random_range(0.6..1.8),
            idleness: random.random_range(0.04..0.18),
            wander: random.random_range(0.25..0.75),
            range: random.random_range(10.0..35.0),
            caution: random.random_range(0.25..0.6),
            load: random.random_range(14..40),
            station: random.random_range(0..3),
            greed: random.random_range(0.9..1.3),
            taste: random.random(),
            haul: random.random_range(2..=5),
        }
    }

    /// A human-like hesitation: usually short, sometimes long.
    pub fn hesitate(&self, random: &mut StdRng, seconds: f64) -> Duration {
        let spread = random.random_range(-1.0..1.0_f64) + random.random_range(-1.0..1.0_f64);
        Duration::from_secs_f64((seconds * self.pace * (spread * 0.6).exp()).max(0.15))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn traits_follow_the_name_and_looks_are_valid() {
        let names = ["Alder", "Birch_77", "Corin", "Doru", "Eskil"];
        for name in names {
            let mut bits = Persona::new(name).look as u32;
            assert_eq!(bits, Persona::new(name).look as u32);
            for count in LOOKS {
                assert!(bits & 15 < count);
                bits >>= 4;
            }
        }
        let mut loads: Vec<i32> = names.iter().map(|name| Persona::new(name).load).collect();
        loads.dedup();
        assert!(loads.len() > 1);
    }

    #[test]
    fn hesitations_vary_but_stay_reasonable() {
        let persona = Persona::new("Alder");
        let mut random = StdRng::seed_from_u64(1);
        let waits: Vec<f64> = (0..200)
            .map(|_| persona.hesitate(&mut random, 1.0).as_secs_f64())
            .collect();
        assert!(waits.iter().all(|wait| (0.15..6.0).contains(wait)));
        assert!(waits.iter().any(|wait| *wait > 1.5 * waits[0]) || waits[0] > 2.0);
    }
}
