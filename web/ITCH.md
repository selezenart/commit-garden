# Commit Garden: itch.io page kit

Paste the fields below into the itch.io project form. Nothing here is personal data.

## Title and URL

- Title: Commit Garden
- Project URL slug: `commit-garden`

## One-line description

A tiny pixel plant that grows when you commit. Type a message, let days pass, keep it alive.

## Short description (page text)

Commit Garden is a cozy pixel-art toy about a plant that lives on your commits. Type a commit
message and press commit: the plant grows. Skip a few days and it wilts, drops its petals and turns
crispy. Replant it, or switch between four species: sprout, cactus, sunflower and fern.

Your garden is saved in your browser (local storage), so it is still there after a reload. No
account, no network, no tracking.

It is the browser version of the Commit Garden desktop widget, which grows a plant from your real
git commits.

Source and desktop widget: https://github.com/selezenart/commit-garden

## Settings

- Kind of project: HTML
- Upload: `commit-garden-web.zip`, tick "This file will be played in the browser"
- Embed options: viewport 640 x 900 (portrait)
- Mobile friendly: on
- Automatically start on page load: on
- Fullscreen button: off
- Release status: Released
- Genre: Simulation
- License: MIT (see the repository)
- Pricing: free

## Tags

pixel-art, cozy, git, programming, toy, idle, plants, short

## Screenshots

1. Sprout, thriving, at 30 commits
2. Crispy sprout with fallen petals
3. Cactus
4. Sunflower
5. Fern
6. Phone width (360 px)

## Upload steps

1. From the repository root run `python3 _tools/build_itch_zip.py`.
2. Upload `dist/commit-garden-web.zip` (git-ignored, rebuilt on demand) as the HTML file.
3. Save as draft, check the embed (size, mobile, the garden surviving a reload inside the frame,
   the GitHub link opening), then publish.
