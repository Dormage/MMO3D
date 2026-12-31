// Everything that changes around launch lives here. Empty values show a
// sensible "not yet" state on the page.
window.SITE = {
  // Address of the leaderboard API, for example
  // "https://play.example.org/api/leaderboard". Empty shows the sleeping bot.
  leaderboardUrl: "/api/leaderboard",
  leaderboardSeconds: 10,

  // Direct links to the client downloads, with an optional size label. The page
  // adds the version number from the update feed (downloads/updates/latest.json).
  downloads: {
    windows: { url: "downloads/MMOBPG-Windows.zip", size: "1.2 GB" },
    linux: { url: "downloads/MMOBPG-Linux.tar.gz", size: "1.2 GB" },
    macos: { url: "", size: "" }
  },

  // YouTube video id. When set, it plays in place of the hosted film files.
  youtubeId: "",

  // Shown in the questions section, for example "15 February to 30 April 2027".
  dates: "",
  // For example "Open to all computer science students at ...".
  eligibility: "",
  prizes: "",

  // Ways to reach the team. Each one shows "Coming soon" on the contact page
  // until it is set. Discord and Telegram also appear in the footer.
  discord: "",   // invite link, for example "https://discord.gg/..."
  telegram: "",  // group link, for example "https://t.me/..."
  email: ""
};
