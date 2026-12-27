# MMOBPG website

A static page with no build step. Upload the contents of `public/` to any web host.
Preview it from the repository root:

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory website/public
```

## Launch settings

Edit `public/config.js` for download links, the leaderboard address, the YouTube
id, dates, eligibility, prizes, and the Discord,
Telegram and email contacts. In `index.html`, change
`og:image` to a full `https://` address once the domain is known.

## Live leaderboard

The page fetches `leaderboardUrl` every `leaderboardSeconds` and shows what it
gets, in the order it gets it. How gold is calculated is up to the backend and
may change before launch. The reply the page expects:

```json
{
  "gold": [{ "name": "Nova", "gold": 1000 }],
  "arena": [{ "name": "Nova", "rating": 1016, "wins": 1, "losses": 0, "draws": 0 }],
  "online": 7
}
```

`gold` is required and is the main ranking. Without `arena` the Gold/Arena
buttons are hidden, and without `online` the player count is left out. If the API
is on another domain, it must send `Access-Control-Allow-Origin`.

For now a provisional version is served at `GET /api/leaderboard` on the game
server's dashboard port (9090 by default).

**Never publish the dashboard port itself.** Its other routes can create
accounts and hand out gold and items. Run a reverse proxy with HTTPS on the game
machine and forward only this one path. For Caddy:

```
play.example.org {
    handle /api/leaderboard {
        reverse_proxy 127.0.0.1:9090
    }
    handle {
        respond 404
    }
}
```

## Film

The page plays Gold Rush: `public/assets/film-1080.mp4` (174 MB) on computers and
`film-720.mp4` (37 MB) on phones and data-saving connections. The host must
support range requests so people can skip ahead. Keep both out of git: GitHub
refuses files over 100 MB. Setting `youtubeId` plays YouTube instead, and both
files can then be left off the host.

## Bosses

"Meet the bosses" shows a silent loop per boss and loads the full clip on request.
To add or replace one, run `boss-clip.sh` with an id, the recording, and the
parts of it (in seconds) that make up the loop:

```sh
website/boss-clip.sh prismarch ~/Videos/MMOBPG/Prismarch.mp4 1-3 7-11
```

Put `END=36` in front to stop the full clip after 36 seconds. The Black Dragon
uses `END=36.1`, because its recording ends with its death.

The script writes the loop, the full clip and the still into `public/assets/`. For a new
boss, also add its line to the list in `public/app.js`. The full clips are kept
out of git, like the film, and must be uploaded to the host.

`asset-brief/` holds the design brief and is not part of the site.
