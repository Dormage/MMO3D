"use strict";
// Community links from config.js: cards on the contact page, plain links in the footer.
{
  const site = window.SITE || {}, contacts = document.getElementById("contacts"), links = document.getElementById("links");
  for (const [name, text, action, url] of [
    ["Discord", "Talk to the team and other players.", "Join Discord", site.discord],
    ["Telegram", "Get news and chat on your phone.", "Join Telegram", site.telegram],
    ["Email", "For anything you would rather not post in public.", "Send an email", site.email && `mailto:${site.email}`]
  ]) {
    const link = (className, textContent) => Object.assign(document.createElement("a"), { className, textContent, href: url });
    if (url && name !== "Email") links.append(link("", name));
    if (!contacts) continue;
    const card = document.createElement("div"), title = document.createElement("h2"), about = document.createElement("p");
    card.className = "card";
    title.textContent = name;
    about.textContent = text;
    const button = url ? link("btn", action) : Object.assign(document.createElement("span"), { className: "btn", textContent: "Coming soon" });
    if (!url) button.setAttribute("aria-disabled", "true");
    card.append(title, about, button);
    contacts.append(card);
  }
}
