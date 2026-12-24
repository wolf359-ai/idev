# CutNine

A very small local web app for tracking softball player development.

You can add players, rate skills, write notes, and see progress over time. Nothing is sent to the internet. Data stays in a file on your computer.

## Get it onto your computer (no Git needed)

A "repo" is just the project folder stored on GitHub. You do not need to know Git. Downloading a zip is enough.

1. Install Python 3 from [python.org/downloads](https://www.python.org/downloads/).
   - On Windows, check the box **Add python.exe to PATH** before you click Install.
2. Download the zip: https://github.com/wolf359-ai/idev/archive/refs/heads/main.zip
3. Unzip the file. You should get a folder that contains `app.py`.

You only download the zip once. After that, CutNine updates itself (see below).

## Run it (and get updates automatically)

Double-click the launcher in that folder:

- **Mac:** `Start CutNine.command`
- **Windows:** `Start CutNine.bat`

Each time you start CutNine this way, it checks GitHub for a newer version,
downloads it if there is one, and then opens CutNine in your browser. If the
computer is offline, CutNine just starts with the version you already have.

## Where your data is saved

Your roster, ratings, notes, and logins are saved in a folder named
**CutNine data** inside your **Documents** folder (`Documents/CutNine data/data.json`),
not in the program folder. Updates, a fresh download, or deleting the program
folder never touch it. Timestamped backups are kept next to it in
`Documents/CutNine data/data_backups`. When CutNine starts, the window shows the exact
location.

If your computer has no Documents folder, CutNine uses `CutNine data` in your home
folder instead. To use a different file, set `CUTNINE_DATA` to its path before
starting.

Leave the window that opens running while you use CutNine. Close it (or press
`Ctrl+C`) to stop. To pick up an update, close CutNine and start it again.

The first time on a Mac, macOS may say the file "cannot be opened because it
is from an unidentified developer". Right-click (or Control-click)
`Start CutNine.command`, choose **Open**, then click **Open** again. You only have
to do this once.

**Moving from an older copy:** older versions kept `data.json` inside the
program folder. The first time the new version starts, it moves that file (and
`data_backups`) into `Documents/CutNine data` for you and renames the old file
to `data.json.moved`. If your players are in a different, older CutNine folder,
copy that folder's `data.json` into the new program folder once before you
start CutNine, and it will be moved automatically.

**Upgrading from idev:** CutNine used to be called idev. The first time an
idev copy starts after updating, it renames `Documents/idev data` to
`Documents/CutNine data` and `idev backups` to `CutNine backups`, and swaps
`Start idev` for the `Start CutNine` launcher (double-click that one from then
on). Settings named `IDEV_…` still work when no `CUTNINE_…` one is set, and
older `.idevbackup` and `idev-backup-…` files still show up and restore.

### Full backups (Site Admin → Backups)

The `data_backups` snapshots only hold `data.json` and stay on this computer.
For a complete copy you can keep somewhere else, open **Site Admin → Backups**:

- **Back up now** saves a full backup to every backup location; **Download a backup**
  saves one to the browser's downloads. A backup has everything: `data.json`
  (teams, players, ratings, notes, schedules, messages, links, contacts, logins
  and settings) plus every photo, attachment, card, resource and store or social
  image.
- **Where backups go:** add or remove locations under **Backup settings**:
  this computer (`Documents/CutNine backups`), **OneDrive**, **Google Drive**, and
  any other folders such as a USB or network drive. Each backup is saved to
  every location, so you can keep one copy here and one in the cloud. OneDrive
  and Google Drive use their desktop apps' sync folders, so install the app
  (OneDrive, or Google Drive for desktop) and sign in. CutNine saves into an
  `CutNine backups` folder there and the app uploads it. CutNine keeps the newest 10
  backups in each location by default. If one location can't be reached (say a
  USB drive is unplugged), the backup is still saved to the others and the
  missed one is reported. Removing a location leaves the backups already there.
- **Saved backups** lists every backup in every location with its date and
  time, location, size and whether it's password protected, with **Download**
  and **Restore** for each.
- **Activity log** records each backup, download and restore: when, who (or
  the schedule) and the result, including any that failed.
- **Schedule:** daily, weekly or monthly at a set time. Backups run while CutNine is
  running; one missed while the computer was off runs the next time CutNine starts.
  A failed scheduled backup tries again an hour later and shows up in
  **Support**.
- **Password:** protected backups are encrypted (`.cutninebackup` files) and can
  only be opened by CutNine with the password. Without the password they can't be
  restored, so keep it somewhere safe. Unprotected backups are plain `.zip`
  files that anyone with the file can read.
- **Restore** a backup from the list, or **Restore from a file…**. Everything in
  CutNine is replaced with the backup, except the backup settings. The data from
  just before is saved to `data_backups/before-restore-….zip` first.

## More than one organization on one computer

Each organization (for example Alpha and Foothill) runs from its own program
folder, with its own data, port and web address. A program folder without the
settings file below runs exactly as described above, on port 8765 with
`Documents/CutNine data`.

To add an organization:

1. Download and unzip a fresh copy (see **Get it onto your computer**) and
   rename the folder, for example `CutNine Foothill`. Start from a fresh download
   rather than copying another organization's folder.
2. In that folder, create a file named `instance.json`:

   ```json
   {
     "name": "Foothill",
     "port": 8766,
     "public_url": "https://foothill.cutnine.app"
   }
   ```

   - `name` (required): letters, numbers, spaces and `. & ' _ -`, up to 60.
   - `port`: a different number for each organization (8766, 8767, …).
   - `data_folder` (optional): where its data lives. Without it, the data goes
     in `Documents/CutNine data - Foothill`.
   - `public_url` (optional): the address families use, for links in emails,
     letters and QR codes.
3. Double-click that folder's `Start CutNine` launcher. The window says
   "Starting Foothill on port 8766" and prints its own one-time coach password.

Updates never replace `instance.json`. Each folder updates itself when you
start it. If two organizations are set to the same port or the same data
folder, the second one stops with a message instead of mixing up their data.
Its ready-made backup folders are its own too (`Documents/CutNine backups - Foothill`,
and the same name in OneDrive and Google Drive), so restore lists never mix.
If you add another folder, such as a USB drive, pick a different one for each
organization.

To give each organization its own permanent address, such as
`https://foothill.cutnine.app`, follow the step-by-step site administrator guide
in [`docs/cloudflare-setup.html`](docs/cloudflare-setup.html) (open it in a
browser). It sets up one Cloudflare Tunnel on the host computer with an address
for each organization's port.

## Host Console (every organization from one page)

On the host computer, the Host Console onboards, watches, backs up, updates,
pauses and deletes organizations from one web page, instead of a folder and
launcher window for each.

1. Double-click `Start Host Console` (or run `python3 host_console.py`). The
   window prints `http://127.0.0.1:8760` and, the first time, a setup code.
2. Open that address, type the setup code, and choose the administrator
   username and password (at least 10 characters).
3. Press **Onboard a team**, type the organization's name, and check the code
   and port it suggests. The console copies the program to
   `~/CutNine/<code>/app`, writes its `instance.json`, starts it, shows the
   one-time coach password, and adds it to the Log In list in `website/`.
4. Work through the three setup steps on its details page: add its Cloudflare
   route, publish the `website` folder, and send the coach their sign-in.

Each organization lives in `~/CutNine/<code>/` with `app/` (the program),
`data/`, `backups/` and `logs/`. Deleted organizations move to
`~/CutNine/archive/` until you remove them. The console's own settings are in
`~/CutNine/console.json` (only your user can read it) and its history in
`activity.json`. `CUTNINE_HOST_HOME` changes the folder and
`CUTNINE_CONSOLE_PORT` the port.

From Terminal, `python3 host_cli.py` does the same jobs when the page isn't
available (over SSH is fine): `status`, `start`/`stop`/`restart`, `pause`
(`--maintenance`, `--stop`, `--message`), `resume`, `backup`, `backups`,
`restore`, `check-updates`, `update`, `rollback`, `reset-coach-password`, `log`
and `console-login` (a forgotten console password). When the console is
running, the command asks it to do the work. It signs in with
`~/CutNine/terminal.token`, a new random key the console writes at each start
that only its user can read and that requests through the tunnel can't use.
When the console isn't running, the command does the work itself. A lock on
`~/CutNine` keeps the two from changing organizations at the same time. Remote
access (Remote Login over a VPN or Tailscale) and the commands are in the
Administrator Guide's *Manage the host from Terminal*.

What it does on its own:

- Restarts an organization that stops, and gives up (with an alert) if it stops
  five times in ten minutes.
- Backs up every organization at 3:00 AM and keeps nightly backups for 30 days.
- Checks each public address every 5 minutes (except while it shows the
  maintenance page), and for updates every 6 hours.
- Sends alerts by email and text when you fill in the Alerts tab.

Updates are staged: try the new version on one organization, then update the
rest. Each is backed up first, put back automatically if it won't start, and
can be rolled back from its menu. Organizations keep running when the console
stops, and the console picks them up again when it starts. An organization you
already run from its own folder can be added with **Onboard a team**, then
**Add it instead**; it stays in its folder.

The console listens only on this computer. To reach it from elsewhere, add a
route for `admin.cutnine.app` to `http://127.0.0.1:8760` in the host's
Cloudflare tunnel and protect it with a Cloudflare Access policy (an email code
for the administrators) before anything else. Don't open the port on the
router. The guide is in
[`docs/mockups/host-console-guide.html`](docs/mockups/host-console-guide.html).

## New organization template

A brand-new site (no data file yet) starts from `templates/new-organization/`:
the club name "Your Team", a shield logo, light-background logo and icon, blue
colors and a blue sign-in page, matching the Help Center pictures. It is applied
once, at the first start; sites that already have data keep their look. For a site
that started from it, Reset → Start over in Theme Studio returns to the template. Edit
`template.json` and the images in the repository to change how new organizations
start (updates replace the folder).

## Maintenance page (Cloudflare Worker)

`ops/maintenance-worker.js` is a standalone Cloudflare Worker that sits in front
of each organization's address (`alpha.cutnine.app/*`). It doesn't change the
CutNine app. Normally it passes every request straight through. It answers in
place (HTTP 503 with `Retry-After`, never a redirect) with a self-contained,
CutNine-branded page in two cases:

- **Automatically**, when the host computer doesn't answer (502, 504,
  Cloudflare's 52x and 530 tunnel errors, or no connection at all). The page
  says the organization will be right back and retries every minute.
- **Planned work**, when the organization is paused in the Host Console with
  **Show the maintenance page** (or its app stopped), or for every address when
  the Worker's `MAINTENANCE` variable is `on`. It shows a Scheduled Maintenance
  badge and the pause message, or the `MAINT_ETA` estimate.

With `STATUS_URL` set to `https://admin.cutnine.app/maintenance.json`, the
Worker reads that public list from the Host Console (at most every 15 seconds,
keeping the last answer for 5 minutes if the console can't be reached). It holds
only the addresses paused for maintenance and their messages. If the console is
behind Cloudflare Access, give that one path a Bypass policy.

`/api` requests and JSON requests get
`{"maintenance": true, "message": …, "error": …, "retryAfterSeconds": …}`, so
the app shows the message. The `BYPASS_TOKEN` secret lets you through, either
as the `X-Maintenance-Bypass` header or by opening the address once with
`?maint_bypass=<token>`, which sets a 12-hour cookie. `ORG_NAMES` (like
`alpha=Alpha Softball`) names each address. Setup and the on/off steps are in
`docs/cloudflare-setup.html` under Maintenance page. Run its tests with
`node --test tests/maintenance_worker.test.mjs`. They also run with the Python
suite when Node is installed.

## Help Center, Administrator Guide and website

`website/` is the public cutnine.app site: the landing page (`website/index.html`)
and the Help Center (`website/guide/`), with step-by-step articles, search and
short captioned videos for the organizations that use CutNine. It says nothing
about hosting CutNine. It is plain static files, so deploy the folder to
Cloudflare Pages or any static host.

Everything about hosting and managing CutNine (install, first sign-in to a new
instance, addresses, backups, updates, troubleshooting) is in the Administrator
Guide, `docs/admin-guide/index.html`. It is not under `website/`, so it is never
published with the site.

The website's **Log In** button opens `website/login/`, where visitors type their
organization's code or address, then their username and password. The form posts
straight to that organization's server (`POST /login/website`), which only accepts it
from the origins in `CUTNINE_WEBSITE_ORIGINS` (default `https://cutnine.app
https://www.cutnine.app`; `off` turns it off). A wrong password lands on the
organization's own sign-in page with a note. Each organization also has a short link, `cutnine.app/login/<code>/`, and can be
paused with a message. The list is `website/organizations.json`, managed with
`python3 tools/organizations.py add|update|pause|resume|remove|list|resolve|check`
(see the Administrator Guide article "List an organization on the Log In page").

The articles are written in `guide_src/` (public) and `guide_src/admin/`
(administrators) and built with `python3 tools/build_guide.py`.
`tools/guide_capture/` re-shoots every screenshot and video from a throwaway demo
club when a screen changes (`shots.py`, `first_run.py`, `videos.py`; they need
Playwright, Pillow and ffmpeg).

## Run it from a terminal (optional)

`python3 start.py` does the same as the launcher. To start without checking
for updates:

1. Open a terminal in that unzipped folder:
   - **Mac:** open Terminal, type `cd ` (with a space), drag the unzipped folder onto the Terminal window, then press Return.
   - **Windows:** in File Explorer open the unzipped folder, click the address bar, type `cmd`, and press Enter.
2. Start the app:

```bash
python3 app.py
```

If that says the command was not found, try:

```bash
python app.py
```

3. Open a web browser and go to http://127.0.0.1:8765

That address only works on the same computer that is running `app.py`. Leave the terminal window open while you use the app. Press `Ctrl+C` in the terminal when you want to stop.

The first launch creates two sample players so you can click around. Your changes are saved in `Documents/CutNine data` (see "Where your data is saved").

## Signing in

CutNine has a single sign-in page: everyone enters a **username and password**.
Which account the credentials belong to decides what they can do:

- **Coach** — full access to the roster, ratings, stats, and notes. The main
  coach login is always a **Site admin** (see [Roles and access levels](#roles-and-access-levels)).
- **Staff** — access depends on their level (Full, Manager, Assistant or
  Read-only), plus the optional **Site admin** role.
- **Player** — read-only access to just their own development.

### Coach login

The **first** time you run `app.py`, CutNine makes a random one-time coach
password and prints it in the terminal:

```
First-time setup. Sign in with this one-time password:
    username: coach
    password: k7mp-x3qd-9wfa
You'll choose your own password right after. Until you do,
a new one-time password is printed each time CutNine starts.
```

Sign in with it and CutNine asks you to choose your own coach password (at least
8 characters, and not `123` or the username) before anything else opens. Until
you do, every other page refuses the one-time password. If you lose the
terminal window, start CutNine again for a fresh one.

Copies of CutNine set up before this change used the default password `123`.
They keep working, but the next sign-in with `123` goes straight to the same
"Choose your password" step, and `123` can't be chosen again.

The sign-in screen is a dark Alpha page set in
Chakra Petch (served from `static/fonts` under the SIL Open Font License,
`static/fonts/chakra-petch-OFL.txt`). Its motion (glowing logo, drifting embers,
the charging Sign in button) turns off when the device asks for reduced motion.
A club logo from Theme Studio replaces the Alpha logo there too. A Site admin can also
restyle the page in Theme Studio → Sign-in page: a split, centered or minimal layout,
an optional cover image, dark and light colors, sparks and other
motion, glow, corners, lettering, logo size and the wording, with a live preview
(`static/login-style.js` applies the settings; `static/login-preview.html` is the
preview, the only page the app allows to be framed). On phones and narrow
windows the logo sits above the form; on screens wider than 900px it is a split
screen, with the logo on the left, the form on the right and a glowing line
between them. **Remember me** keeps only the username in this browser (never the
password), so the next visit fills it in. A wrong username or password shows a
banner above the form, and a Caps Lock warning appears while typing the password.

The coach password is stored only as a salted hash in `data.json`, never in
plain text. To set it from the command line instead (for example on a server,
or if you forget it), start CutNine with an environment variable. This skips the
setup step and replaces whatever password was there:

```bash
CUTNINE_ADMIN_PASSWORD="your-own-password" python3 app.py
```

The coach username defaults to `coach`; change it with `CUTNINE_ADMIN_USERNAME` if
you like.

### Privacy Policy and Terms

The sign-in page links to a **Privacy Policy** (`static/privacy.html`) and
**Terms of Use** (`static/terms.html`), with the club name from Theme Studio filled
in. The wording is a plain-language draft: have your league or a lawyer review
it before families sign in, and edit the two files to match your club.

The first time a player or parent signs in, they see a "Before you continue"
step and must tick that they agree before anything else opens. The date is
saved on their login. Coaches can see it in the login button's tooltip on Roster
& Logins and in the parent login box in Contacts. When you change the wording,
update the date on both pages and `TERMS_VERSION` in `app.py`, and every family
is asked to agree again at their next sign-in. Coach and staff logins don't see
this step.

### Giving a player a login

1. Sign in as Coach, click **Roster & Logins** in the side menu, and open the
   **Logins** tab. It lists every player and whether they have a login.
2. Click **Set login** next to the player, then choose a username and password
   and share it with them (or their family).
3. The player opens CutNine and signs in with those credentials. They see only
   their own skills, ratings, stats, notes, and progress — they cannot see or
   change anyone else.
4. To turn off access, click **Remove** next to the player on the **Logins** tab
   (or **Reset login** to set new credentials; the old ones stop working).

### Forgot password

Staff, players and parents can reset a forgotten password themselves with
**Forgot password?** on the sign-in page, once email or texting is set up
(Site Admin → Email & texting). They enter their username and get a six-digit
code that works for 15 minutes, then type the code and a new password.

- **Staff**: the code goes to the email or phone in their **Contact** field.
- **Players**: it goes to the email and phone of the family contacts linked to
  the player.
- **Parents**: it goes to their own email and phone on their contact.

The page always says the same thing whether or not the username exists, so it
can't be used to find out who has an account. A code works once and stops
working after 5 wrong tries; an account can get a new code once a minute and
5 an hour, and one computer can ask 10 times an hour. Wrong codes count toward
the same lockout as wrong passwords. A reset signs that account out
everywhere. Codes are kept only in memory, so restarting CutNine cancels them.

Anyone with no email or phone on file still asks the coach, who sets a new
password on **Roster & Logins**, **Team & Staff** or the contact. Site Admin →
Support → Activity shows each request, including ones that couldn't be sent
because nothing is on file. The main coach password can't be reset this way;
it is set where CutNine runs (see [Coach login](#coach-login)).

### Two-step sign-in

After the password, CutNine can ask for a 6-digit code from an authenticator
app (Google Authenticator, Microsoft Authenticator, 1Password and similar).
There are no text-message codes.

- **Turn it on**: click your name at the bottom of the menu (**Your
  account**), then **Turn on**. Scan the QR code, type the code, and save the
  10 one-time **recovery codes** (shown only once; Copy, Download or Print).
- **Signing in**: type the code from the app, or choose **Use a recovery
  code**. **Email me a code** appears when the login has an email address and
  email is set up (staff use their Contact email; players and parents their
  family's). **Remember this device for 30 days** skips the code on that
  browser until it expires, the password changes, or **Forget remembered
  devices** is used.
- **Who must use it**: Site Admin → **Sign-in security** chooses *Coach and
  all staff*, *Site admins only* or *No one has to*. Families and players can
  always turn it on for themselves; it's never required for them. People who
  must use it set it up at their next sign-in, or right away in Your account
  if they're already signed in. New organizations start with *Coach and all
  staff*; organizations that existed before this setting start with *No one
  has to*.
- **Lost phone**: sign in with a recovery code. Otherwise a Site admin uses
  **Reset** in Sign-in security, which turns it off and signs that login out
  everywhere. The main coach login is reset on the host computer with
  **Reset coach password** in the Host Console (or `--reset-coach-password`),
  which also turns off its two-step sign-in.

Each code works once, and a code is accepted up to 30 seconds early or late,
so the computer and phones need their clocks set automatically. Five wrong
codes end the sign-in, and wrong codes count toward the same lockout as wrong
passwords. Secrets and hashed recovery codes are kept in the data file (and so
in backups); a pending sign-in is kept only in memory for 10 minutes. Signing
in from the CutNine website lands on the code step when one is needed.

### Use on your phone

Phones and tablets on the same Wi-Fi as the computer running CutNine can use it
too. In **Site Admin → Use on your phone**, scan the QR code with the phone's
camera (or type the address shown under it) and sign in as usual. The tab warns
you if `CUTNINE_ADMIN_PASSWORD` sets the coach password to `123`, or if CutNine was started
with `HOST=127.0.0.1`, which keeps it to this computer only. If the page won't
open on the phone, the tab's help section explains how to let CutNine through
the Mac or Windows firewall.

#### Public link (outside your Wi-Fi)

To test from phones on cellular data or another network, or to try the
**Accept** and **Decline** buttons in a tryout letter from a family's phone,
press **Turn on public link** on the same tab. CutNine starts a free
[Cloudflare quick tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-apps/do-more-with-tunnels/trycloudflare/)
and shows a temporary `https://….trycloudflare.com` address with a QR code. No
Cloudflare account is needed. The first time, it downloads Cloudflare's
`cloudflared` program (about 40 MB) into the `tools` folder next to your data,
unless `cloudflared` is already installed (for example with
`brew install cloudflared`).

- Letters and payment links sent while the public link is on use its address,
  so they open from anywhere. They stop working when the link is turned off or
  CutNine stops, and the address changes each time it starts, so use it for
  testing, not for real letters.
- It won't start while the coach password is `123` or a one-time password.
- For a permanent address, set up a named Cloudflare tunnel (see
  [`docs/cloudflare-setup.html`](docs/cloudflare-setup.html)) and set
  `public_url` in `instance.json`, or start CutNine with
  `CUTNINE_PUBLIC_URL=https://your.address`. Links in emails and texts then always
  use that address.

### Roles and access levels

| Who | Site Admin | Roster & Logins, Team & Staff | Ratings, notes, messages | Family contacts | Browse players |
| --- | --- | --- | --- | --- | --- |
| **Main coach login** (always a Site admin) | Change | Yes | Yes | See and edit | Yes |
| **Site admin** (Full staff with the role) | Change | Yes | Yes | See and edit | Yes |
| **Full** | View only | Yes | Yes | See and edit | Yes |
| **Manager** | — | — | Yes | See | Yes |
| **Assistant** | — | — | — | See | Yes |
| **Read-only** | — | — | — | — | Yes |

**Site admin** is a role on top of Full access. Only Site admins change the
settings that affect how CutNine runs: everything in **Site Admin** (email and
texting, test sends and bounce handling, organization payment settings and
whether families see Fees, calendar sync, backups and restores, the public
link) and the club's look in **Theme Studio**. Backup files can only be downloaded by Site admins, because a
backup holds every password hash and key.

- **The main coach login is always a Site admin** and can't lose the role, so
  the club can't lock itself out.
- **Full staff without the role** still open Site Admin, but read-only: every
  tab shows a "View only" banner naming the Site admins, and nothing can be
  changed (the server refuses too). Private calendar links and the Twilio
  Account SID are shortened to their last four characters; passwords, tokens
  and keys are never shown to anyone.
- **Giving the role.** On **Team & Staff → Staff**, a Site admin ticks **Site
  admin** in a staff member's form (or right-clicks the row → **Make Site
  admin**). It needs Full access. For someone who only looks after the site,
  add them as staff with Full access and Site admin and leave every team
  unticked; they reach every team. Rows show a **Site admin** tag.
- **Only Site admins** give or remove the role, and only they can edit, reset
  the password of, or remove a Site admin staff member. Changing a Site admin's
  access below Full removes the role (the form asks first). Every grant and
  removal is recorded in **Site Admin → Support → Activity**.
- **Upgrading:** staff who had Full access before this role existed are not
  Site admins. They keep everything else and see Site Admin read-only until the
  coach gives them the role.

Turning Fees on or off for families needs the Site admin role. Changing the
other payment settings (payment apps, card payments, reminders, receipts, the
sibling discount) needs the Site admin role and **Manage** fee access; the main
coach login has both. Adding fees, recording payments and choosing what staff
see keep following the fee access set on the Fees page.

### Admin pages

Coaches and Full-access staff see three extra pages in the side menu:

- **Roster & Logins** — the **Players** tab adds players, imports a roster, and
  manages everyone in a sortable table: right-click a player (or click **⋯**)
  to edit them, open them in Player Development, set or remove their login, or
  delete them. The **Logins** tab sets, resets, or removes player logins.
- **Team & Staff** — the **Teams** tab adds and edits teams, starts a new
  season, and links a GameChanger schedule. The **Staff** tab adds staff and
  manages their access.
- **Site Admin** — the **Support** tab shows the version number (from the
  `VERSION` file; the support bundle also includes the build's commit id),
  health checks and logs, **Email & texting** connects email and Twilio for family messages,
  **Calendar sync** manages every team's GameChanger calendars, **Backups**
  makes and restores full backups. Only Site admins change
  these; other Full staff see them read-only.
- **Theme Studio** (Site admins only, above Site Admin in the menu) — one screen
  for the look of the site, with a live preview in light and dark and at
  computer and phone sizes. **Sign-in page** sets the page's layout, wording,
  cover image, colors (a dark set and an optional light set), lettering and
  effects; **App** sets the club name, the light and dark mode logos, the
  favicon, three colors and the default mode (dark, light or match device);
  **Mobile** sets the home-screen name and icon and the phone status bar color
  (served in `/manifest.webmanifest` and `/apple-touch-icon.png`). Changes have
  undo and redo, can be saved as a draft that only Site admins see, and go live
  for everyone with **Publish theme**. Pictures uploaded for a draft are kept
  apart until it's published; unused ones are removed after a day.

### Adding a staff member

On **Team & Staff → Staff**, click **Add staff**. When you add a staff member (coach or team helper), the **Add staff** form has an
optional login section: give them a **username** and **password** and they sign
in with those. Their access level (Full, Manager, Assistant, or Read-only)
controls what they can see and change. Leave the login blank to add someone to
the staff list without sign-in access. Staff added before usernames existed can
still sign in with their name until you set a username for them.

Pick their **Role** from the list (Head Coach, Co-Head Coach, Assistant Coach,
Director, Manager, Administrator and other common roles), or choose **Other…**
to type one in. Head Coaches and Co-Head Coaches are named on their teams' progress reports.

**Past season staff.** Staff assigned to a team that has moved to a new season
are listed in **Past Season Staff**, a minimized section at the bottom of the
Staff tab. Open it to see one table with each person's past season (team name,
season and year) next to their role and contact; the same actions work there.
Someone who was copied to the new season appears in both places, and someone
who was only on the old team appears only in the past season table. Whether
the section is open is remembered on that device.

To manage someone later, right-click their row in **Team & Staff → Staff** (or
use the row's **⋯** button). The menu lets a Full-access user:

- **Edit details**: the Add staff form opens filled in, so you can change their
  name, role, email/phone, access level, teams, username or password (leave the
  password blank to keep it). Double-clicking a row, or pressing Enter on it,
  opens the form too.
- Change their **access level** (Full, Manager, Assistant or Read-only). It
  takes effect right away, even if they're signed in.
- **Change password**, **Give sign-in access** to someone without a login, or
  **Revoke sign-in access**, which clears their password and signs them out
  everywhere.
- **Remove from staff**, which also signs them out.
- **Make Site admin** or **Remove Site admin role** (Site admins only, for Full
  staff).

A Site admin's row is view-only for Full staff who aren't Site admins.

Clearing the username in the form reverts them to name-based login.

Passwords are stored only as salted hashes, never in plain text. If you serve
CutNine over HTTPS behind a proxy, set `CUTNINE_HTTPS=1` so the session cookie is
marked `Secure`.

## What you can do

- **Team filter** — with more than one team, pick which teams to show on Schedule, Reports, Resources, Store, Social and Contacts from the **Teams** menu: check one or more teams, or use **All softball teams** / **All baseball teams** when there are both. With more than six teams the menu has a search box, and past seasons are listed only after **Show past seasons**. **All teams** shows everything, and the choice carries over between pages. The player table on Roster & Logins has the same kind of menu for its Team filter. On a phone the Schedule and Coming up event types work the same way, from an **Events** menu beside **Teams**
- **Players** — name, position, and jersey number
- **Player photos** — on **Roster & Logins**, open a player with **Edit player** (double-click the row or right-click it) and use **Upload photo** at the top. The original file is kept untouched (JPEG, PNG or WebP up to 25 MB) so professional photos can be reused for the website and social posts; **Download original** gets it back and **Replace** or **Remove** change it. The app also keeps a small copy for progress reports and the player's own avatar. Photos save as soon as they upload, are stored in `CutNine data/player_photos`, and are only shown to signed-in coaches, staff and that player. Each season keeps its own photo: a new season starts blank, and **Past seasons** in Edit player holds the photo for each earlier team, which reports, player cards and avatars use when that past season is picked
- **Roster card view** — **Cards** on Roster & Logins shows each team as a photo sheet (class year, photo, name, number and positions, an accent-colored line between rows), sorted by class, number or name; **Print cards** prints four across, one team per page, in the site's light or dark mode
- **Roster import** — preview and import players from a GameChanger Stats CSV or pasted list
- **Skills** — hitting, fielding, throwing, and other softball skills
- **Ratings** — click 1–5 on a skill; click the left half of a circle for a half point (e.g. 3.5). Each click is saved as a new rating
- **Resources** — upload rule books, league documents and waivers, or add links to training videos; send them to players, flag them for review, and see who opened them
- **Saved locations** — keep the fields and venues your teams use under **Locations** on Schedule (address, fields, phone, parking and directions, staff-only notes), pick one with its field when adding an event or tryout, and families get the address, an Open in Maps button and parking notes on each event
- **Repeating events** — tick **Repeats weekly** when adding an event, pick the days (each with its own times), every week or every 2 weeks, and an Until date; edit or delete one event or that one and all later ones
- **GameChanger schedule** — paste a team's GameChanger calendar link and its games, times, and fields stay in sync on the Schedule
- **GameChanger stats** — common offense and defense totals (AVG, OBP, SLG, OPS, and FLD% are calculated)
- **Skill radar** — a spider chart of every skill's current rating, so strengths and weaknesses stand out at a glance
- **Notes** — short coaching notes for a player
- **Contacts** — one directory of families, coaches and staff, and outside contacts like umpires and league officials, with tap-to-call, copy emails, a printable emergency sheet and a phone contacts export
- **Progress** — see how a rating changed from the first score to the latest one
- **Reports** — ready-made reports for management, coaching and staff, plus a progress report for each player to print or send home and player cards with each player's photo and stats
- **Ratings colors** — the 1–5 dots shift from red (needs work) to green (strong) as a skill improves

## Import a GameChanger roster

GameChanger does not provide a separate roster CSV, but staff can export a Stats
CSV that contains the same player list:

1. In GameChanger, open your team and go to **Stats**.
2. Choose **Export Stats** and save the CSV.
3. In CutNine, click **Roster & Logins** in the side menu, select the CSV under
   **Import roster** on the **Players** tab, and preview it.
4. Confirm the import.

CutNine reads GameChanger's `Number`, `First`, and `Last` columns (or `#` and
`Roster`). If position is not included,
the player is added as Utility and can be edited later. You can also paste one
player per line, or use CSV rows such as `7,Alex Rivera,SS`. Existing players
with the same name are skipped.

## Import GameChanger stats

Use the same GameChanger **Export Stats** CSV to fill in each player's season
totals instead of typing them in:

1. In GameChanger, open your team, go to **Stats**, and choose **Export Stats**.
2. In CutNine, open **Player Development → Game stats** and click **Import CSV**.
3. Pick the team the file is for, then select the CSV (or paste it). The preview
   shows each matched player's old and new GP, AB, H, HR, RBI, AVG, OPS and E.
4. Check any players in the file who aren't on the roster yet to add them to
   the team with their stats (they start as Utility), then click **Update N players**.

The **Game stats** tab lists every player's season totals in a table you can
sort by any column; click a name to see or edit every stat. Only coaches and
staff see it. **Import history** below the table shows who imported which file,
when, and for which team. The latest import can be undone: every player's stats
go back to what they were, and players it added are removed unless they have
ratings, notes, a login or a photo by then. Undo is refused if a player's stats
were edited by hand or a new season started after the import.

Every import first saves each player's stats as they were, so nothing is
overwritten for good. The history follows the team filter. Each entry has a
**File** button to download the CSV that was imported (the last 10 files are
kept), and **Go back to this file** to put every player back to the numbers
that earlier import gave them. Going back is logged as its own entry, so it can
be undone too.

If the file's players are on a different team than the one picked, the preview
says which team they're on, with a button to switch, and marks each of those
rows so they aren't added a second time.

A past-season team (one that moved up to a new season) can be picked too. Its
rows are matched to the roster saved when it moved up, and the stats go into
each player's record for that season; their current-season stats don't change.
Game stats shows those saved numbers when the past team is selected, and the
import can be undone or gone back to like any other.

Rows are matched to players on the chosen team by name (`First`/`Last`,
`Name`, or `Last, First`) **and** jersey number, since teammates can share a
number. A roster player with no jersey number is matched by name alone. If the
name matches but the number doesn't, the preview lists that row with both
numbers so you can fix the roster (or the file) and import again. Batting stats come only from GameChanger's Batting
columns and PO/A/E/DP from its Fielding columns, so pitching totals never
overwrite a hitter's line. Innings played comes from the Fielding group's
`Total` column (GameChanger's `INN` there is innings caught). If GameChanger
lists a player twice (two team profiles), both rows are added together, just as
its Totals row does. Stats the file doesn't include keep their current values.
Each import replaces the imported totals, so import the full-season export
rather than a single game.

## Reports

**Reports** in the sidebar opens a catalog of ready-made reports. Every report
follows the team switcher, covers the last 7, 30, 60 or 90 days, 6 months or a
year, sorts by any column, prints, and downloads each table as a CSV file for
Excel or Google Sheets. "Change" always compares a player's latest ratings with
where the same skills stood at the start of the period.

**Saved reports.** Coaches and *Full* and *Manager* staff can press **Save
view** on any report to keep it with its period, teams and column sort under a
name, like "12U attendance, last 90 days". Saved reports are listed at the top
of the catalog for everyone on staff; clicking one opens the report and sets
the team switcher to its teams. Open a saved report and press **Save view**
again to **Update** it or **Save as new**.

**Management**
- **Program overview**: each team's players, average rating and change, how
  many were rated this period, who can sign in, family contact coverage,
  events held, the share of yes answers, and what's coming in the next 14 days.
- **Attendance**: each player's yes, no and unanswered events (from the
  Schedule), lowest first.
- **Forms & waivers**: shared waivers and league documents, who has opened each
  one, and the players to follow up with.
- **Fundraising**: goal, raised, percent of goal and what's left.
- **Season summary**: for every team that started a new season (Teams → New
  season), this season next to last season: players, average rating, ratings
  and notes logged, events held, the share of yes answers, money raised and
  GameChanger stats, plus how each returning player's rating moved and who
  didn't come back. It ignores the period picker.
- **Family contacts & logins** (coach, *Full*, *Manager* and *Assistant*
  staff): players missing a family contact, an emergency contact, a phone
  number or any login.

**Coaching**
- **Team skill averages**: every skill by team, with the change this period.
- **Team trends**: line charts of each team's average rating, the share of
  yes answers and the ratings and notes coaches logged, one point per day (7
  days), week (30 to 90 days) or 30 days (6 months and a year), with the
  numbers behind them in a table.
- **Most improved**: who climbed the most (and their biggest gain), and who
  slipped.
- **Needs attention**: not rated in 21 days, an average under 2.5, a drop of
  0.25 or more, or saying yes to fewer than 60% of events.
- **Stats leaders**: hitting (AVG, OBP, SLG, OPS and counts) and fielding.
- **Measurables & records**: exit velo, pitching and infield velocity, distance
  and running speed, plus personal records set this period.
- **Depth chart**: players at each position, with backups who list it second.

**Staff**
- **Coaching activity**: ratings and notes logged for each player this period.
- **Messages & replies**: messages sent, the share read, and family replies
  still waiting for an answer.

**Families: player progress reports.** A one-page report card for each
player: overall rating and change, events attended, batting, new personal
records, strengths and what they're working on, every skill's start and
current rating, season stats, measurables, assigned drills, recent coach notes
and what's coming up. **Preview** any player, tick players to **Print** their
reports (one per page), or **Send** them. Coaches, *Full* and *Manager* staff
can send: each family gets only their own player's report in Messages, with an
optional note, and it can also go by email or text to family contacts who
opted in. Players and parents see their own report any time under **My
report**, and a sent report has an **Open full report** button.

**Automatic sends.** Under **Automatic sends** on the progress reports page,
set up a schedule to send every player's report to their family weekly or
monthly (for example the 1st of each month at 5 PM), for every team or the
teams you pick, with the period, design, written summary, note and email or
text choice it should use. Each schedule shows its next send and how the last
one went, and can be sent now, paused, edited or deleted. CutNine has to be
running at the scheduled time; a send it misses goes out the next time it
starts, and failures are counted in Site Admin → Support and listed in the
support bundle. Only progress reports can be
sent this way: the other reports are tables for staff, so save them instead.

Tick **Written summary** to swap the rating, events, batting and records boxes
for a short paragraph about how the player is doing: her rating and change,
strengths and biggest gain, hitting, new personal bests, events she said yes
to and what she's working on next. It's written from the report's own numbers,
so the preview, the printout and the message sent home all match, and a
report sent this way opens with the summary too. The app remembers your choice
on that device.

Pick a **Design** for the report: *Classic* (black and white, easy on ink),
*Team* (Alpha navy and orange) or *Matchday* (bold black with orange, red and
yellow slashes, like a match-result post). Three more are full-page player
evaluations in black, orange and red: *Scoreboard* (season line, skill bars and
a measurables panel), *Player card* (photo sidebar with jersey number and
measurables, an overall rating ring and skill blocks) and *Diamond* (key skills
on a ball diamond, offense, defense and mound dot ratings, and a season stats
bar). They name the team's head coach and season, and leave ruled lines for
notes. The headline font is Oswald, served from `static/fonts` under the SIL
Open Font License (`static/fonts/OFL.txt`). Every design
carries the Alpha logo, shows in the preview and the printout, and a report you
send opens in the design you picked.

**AI-written summaries.** In a player's preview, pick an AI and click **Write
with AI** for a warmer, more thoughtful paragraph that celebrates her progress
and encourages her to keep working as a developing player. Only her first name
(her last name is removed from coach notes too), ratings, stats, measurables,
attendance, assigned drills and recent coach notes are sent. Click **What was
sent** to see exactly what goes out.

- **Free websites** (ChatGPT, Claude, Gemini, Microsoft Copilot) need no setup
  or account key. The app opens the site in a new tab with the request filled in
  (or copied, for Gemini), you send it there, then paste the reply back and
  click **Save**.
- **Direct services** write it in one click and can do every picked player at
  once (**Write N with AI**). An admin adds them under **AI settings**:
  - Free: Google Gemini and Groq (free API keys), and **Ollama**, which runs a
    free model on this computer with nothing sent online.
  - Paid: OpenAI (ChatGPT), Anthropic (Claude), xAI (Grok), Mistral and
    DeepSeek. Create an API key on the company's developer site and add a few
    dollars of credit; a report costs well under a cent. A Gemini key also
    works as paid once billing is turned on in Google AI Studio.
  - Every AI is listed in the menu. One that isn't set up says "needs setup",
    and admins get a **Set up** button that jumps to its key. You can change
    each service's model name if a newer one comes out.
- **Edit** any summary before it goes out, **Rewrite with AI** for a fresh one,
  or **Use auto summary** to go back to the one written from the numbers. The
  saved paragraph is used for that player and period in the preview, the
  printout, the message sent home and the family's **My report**.

Free websites and free API tiers may use what you send to improve their AI.
Keys are saved in the data file and never sent back to the browser.

**Families: player cards.** A trading card for each player, with the
selected card on top and the players in a table below. Click a player and the
card fills in with her photo (the original from **Edit player**), name,
number, position, team and season stats; the back has a full stat table and
her details. Coaches, *Full* and *Manager* staff can use it.

- **Templates**: *Lightning* (dark with an orange glow, like a modern insert),
  *Classic* (vintage card stock with a team-color border) and *Clean*. Pick the
  card color, the season label and which four stats go on the front, and give
  each player an optional tagline (for example "Base Bandit").
- **Your own design**: make a 750 × 1050 px card in Canva, Adobe Express or any
  design app with a see-through photo window (or a top window), export it as a
  PNG and upload it. The app puts each player's photo behind it and her name
  and stats along the bottom.
- **Save card** keeps the finished card with the player: the front and back are
  saved as print-quality PNGs in `CutNine data/saved_cards`, with the template,
  season, who saved it and when. The saved card shows under the preview with
  **Front** and **Back** downloads and **Remove**, and the players table has a
  *Saved card* column. Saving again replaces it (the app asks first); tick
  players and use **Save N cards** to save several at once. Deleting a player
  removes their saved card.
- **Download PNG** saves a print-quality card (1500 × 2100 px) for social posts
  or the website. **Print card** prints one front and back at real card size
  (2.5 × 3.5 in), and **Print sheet** prints the ticked players nine to a letter
  page, fronts then backs lined up for double-sided printing.
- **Canva**: an admin creates a free integration at
  [canva.com/developers](https://www.canva.com/developers/integrations), adds
  the redirect URL shown on the page, pastes its Client ID and secret, and
  clicks **Connect Canva**. Then choose one of your team's Canva *brand
  templates* with data fields, match each field to player information (most are
  matched automatically by name) and click **Make card in Canva**: the app
  fills a copy of the template with the player's text and original photo and
  gives you a link to open it in Canva. Brand templates and filling them need a
  Canva Enterprise team; without one, use **Your own design**. The Canva
  secret and sign-in are kept in the data file and never sent to the browser.

## Resources

The **Resources** page (book icon in the menu) keeps the team's paperwork in one
place. Coaches and Manager-level staff can:

- **Upload a document** (PDF, Word, Excel, PowerPoint, text, images, video or
  audio, up to 100 MB; set `CUTNINE_MAX_UPLOAD_MB` to change the limit) or **add a
  link** (YouTube, Hudl, the league site, an online waiver form).
- Give each item a category (Rule book, League document, Waiver or form,
  Uniforms & equipment, Training video, Link, Other) and a team, or leave it for all teams.
  If none fits, pick **+ New category…** at the bottom of the Category list,
  type a name and choose **Add category**. New categories (up to 30 per page)
  appear in the list, the **Categories** pop-up and the grouped view for
  everyone. Drills & Plans keeps its own list.
- **Manage categories…** at the bottom of the **Categories** pop-up renames or
  deletes the categories your staff added (the built-in ones stay as they are).
  Renaming keeps everything filed under it. Deleting one that still has items
  (Recently deleted included) asks where to move them first, for example to
  **Other**; drills can't be moved into the plan categories. Renames and deletes
  show in Site Admin → Support → Activity.
- **Preview** an item without leaving the page: click its title, its
  **Preview** button, or select the row and press Space. PDFs, text files,
  photos, videos, audio and YouTube or Vimeo links show in the preview; other
  websites and Office files can't, so the preview offers **Open in new window**
  and **Download** instead. When a player previews an item, it counts as
  opened.
- **Send** an item to the whole team or chosen players. It appears on their
  Resources page marked *New*, and a message lands in their inbox. Each row
  shows how many of them have opened it (hover to see who).
- **Flag for review** with a note (for example "check for the 2027 edition").
  Flags are visible to coaches and staff only; **Mark as reviewed** clears it.
- **Pin** important items to the top, **edit** details, **copy the link**,
  **stop sharing**, or **delete**. Right-click a row (or use its **⋯** button) for
  every action.
- Filter by status with the chips beside the page title (Needs review, Shared
  with players, Not shared, Recently deleted), and by category with the
  **Categories** pop-up: tick one or more categories, or **Everything**.

A starter set is added the first time the app runs: the 2026 USA Softball
rule book, the All Star Tournaments (AST) fastpitch rules, the USA Softball vs
NFHS vs NCAA rule differences, USA Softball certified bats, a player medical
release form, CDC HEADS UP concussion training, and Coaching Youth Softball
drill videos and practice plans. They start unshared; send the ones you want
players to have. Delete any you don't need and they won't come back.

**Deleting is safe.** Delete moves an item to **Recently deleted** (the chip
beside the page title, next to the status filters) and shows an **Undo** link right away. Items stay
there for 30 days, so you can **Restore** them (sharing and "opened by"
history come back too), then they and their files are removed for good. You can
also **Delete forever** one item or **Empty Recently deleted**. Players lose
access the moment something is deleted.

Players only ever see items that were shared with them. Uploaded files are saved
in a `resource_files` folder next to your data file; the automatic data backups
cover the list of resources but not the files themselves, so keep originals of
anything important.

## Drills & Plans

**Drills & Plans** works just like Resources (upload files or add links, search
and filter, send to the team or chosen players, see who opened what, pin, flag,
and Recently deleted), with drill categories: hitting, pitching, fielding,
throwing, baserunning, catching, conditioning, practice plans, workout plans and
program sessions. Players see the drills and plans shared with them on their
own Drills & Plans page.

**Programs** bundle several files into one ordered plan, like a 10-week hitting
plan. Send a whole program to players at once (they get one message and every
file in it), **Make a copy** of a program to adapt it, or create your own with
**New program**: pick files from the library, put them in order and give each a
label such as "Week 3". Deleting a program keeps its files in the library.

The first time the app runs it adds printable PDF drill sheets (tee work, front
toss, wrist snaps, ground balls, catcher blocking and more), practice plans
(90-minute, 2-hour and pre-game), workouts (in-season strength, at-home and arm
care), and four premade programs: the **10-Week Hitting Plan**, an 8-week
**Pitching Program**, **4-Week Preseason Conditioning** and a **Practice Starter
Kit**. They start unshared, and deleted ones don't come back.

## Contacts

**Contacts** (in the sidebar for staff) is one searchable directory with four
tabs:

- **Everyone**: every contact below in one alphabetical list.
- **Families**: each player's parents, guardians and other contacts, grouped
  by team (more below).
- **Coaches & staff**: from Team & Staff, with the phone or email in each
  person's *Contact* field. Change these on Team & Staff.
- **Outside contacts**: league officials, umpires, fields and venues,
  opposing coaches, tournament directors, trainers, vendors and anyone else.
  Each has an organization, a category and the teams it's for (leave the teams
  unticked for every team). The coach, *Full* and *Manager* staff can add
  them with **Outside contact**; staff limited to some teams can only add them
  for their own teams. All staff can see them.

Use the Teams menu and search on any tab. **Copy emails** copies the addresses
in the current list, and **Save to phone** downloads a `team-contacts.vcf` file
of everyone shown with a phone or email; open it on your phone to add them
to your contacts.

### Family contacts

- **One entry per person.** Add a contact once and tick every child they're a
  contact for, so a mom with two daughters on different teams is entered only
  once. On a player's Player Development page, **Family contacts** shows just
  that player's family and lets you **Link** someone already listed.
- **Each contact** has a name, relationship, phone, email, the best way to
  reach them, and *Primary*, *Emergency* and *Approved for pickup* flags, plus
  notes.
- **Reach them fast.** Tap a phone number to call, **Text** to send a text, or
  an email address to write. **Copy emails** copies the addresses of every
  family shown (use the Teams menu and search to narrow it); paste them in
  the Bcc line. **Missing contacts** shows players with nobody listed.
- **Emergency sheet** prints one page per team with each player's contacts,
  emergency and primary first.

**Who sees it.** The coach and *Full* staff can add and edit contacts.
*Manager* and *Assistant* staff can see them, only for their own teams if
they're limited to some teams. *Read-only* staff don't see family contacts at
all.

**Families keep it up to date.** On the player's login, **My family** shows
that player's contacts. Families can add, fix or remove their own contacts
(but never see other families'). Contacts a family changed are marked
*Updated by the family* for coaches. Deleting a player removes them from their
contacts, and a contact who no longer belongs to any player is deleted.

### Parent logins

A parent can have their own sign-in instead of sharing the player's. Open the
contact (the coach or *Full* staff), and under **Parent login** choose a
username and password, then click **Set login**. The parent sees the same pages
as their player's login, for every child linked to that contact; a **Viewing**
menu next to their name switches between children. Unlinking a child or
removing the login signs them out of that child (or out entirely).

## Messages

**Messages** in the sidebar is a full page. The coach, *Full* and *Manager*
staff can send a message to:

- **Every team** or **One team** (players and their families),
- **Hand-picked players** (search and tick any players across teams),
- **All staff** or **Hand-picked staff** (tick one or more staff members).

**Layout for coaches and staff.** Messages is a two-pane inbox. The folders run
across the top and the list is on the left; the open message or conversation is
on the right. On a phone you see the list first, then the conversation full
width with a **Messages** back button. The folder you last used is remembered
per person on that browser, and the arrow keys move between rows.

- **Conversations** has one row per family thread, with families waiting on a
  reply first (**Needs reply**, and the folder shows how many), then the most
  recent. A thread is a family's reply to something you sent, or a conversation
  the family started. Open one to see what you sent (as a quote you can **Show
  all** of, with **View original**), the replies as chat bubbles (yours on the
  right), and a reply box pinned at the bottom (**Ctrl+Enter** sends; unsent
  text is kept for each thread). A **New** line marks the replies you hadn't
  seen yet.
- **Team** is the team channel, a group chat for everyone on the team (see
  [Team channel](#team-channel) below).
- **Announcements** is what you sent to teams or players, each with *Read 3/11*
  and its reply count. Open one for **Pin**, **Edit**, **Archive**, **Delete**,
  the attachment and linked resources, email and text results, and a list of
  the families who replied (click one to open that conversation).
- **Staff** is the staff board and messages to staff; the folder shows how many
  you haven't read, and opening one marks it read for you.
- **Notices** holds the automatic messages (progress reports, player and
  baseball cards, store and fundraiser notices, shared resources and practice
  plans) so they stay out of the main list. They are still searchable.
- **Archived** appears when something is archived. **Archive** moves a message
  out of the list for all coaches and staff (families keep it); **Move back**
  restores it.

The search box looks through the folder you're in, and the folder counts show
how many matches each one has. **New message** (top right of the page) opens the
composer in the right-hand pane instead of a pop-up; after you send, the new
message is selected so you can see its read count. Staff without permission to
send see the same inbox without the reply box, **New message** and the edit
tools.

**Layout for players and parents.** Families get the same two-pane inbox, with
these folders:

- **Messages** has team announcements, messages sent just to that player, and
  the conversations the family started with a coach. The newest activity is at
  the top (a coach's answer moves a conversation up), pinned messages first.
- **Team** is the team channel for the player's team (for a parent, the player
  picked in the switcher).
- **Notices** holds the automatic messages (progress reports, player cards,
  store and fundraiser notices, shared resources and practice plans), each with
  its own icon.
- **Archived** appears when the family has archived something.

Unread messages are bold with a dot, the folders show how many are unread, and
the Messages icon counts them. Opening a message marks it read (a coach's
answer makes it unread again); **Mark all read** clears them all. Open a
message to see its text, attachment and linked resources, **Open full report**
on a progress report, and the family's private replies as chat bubbles (the
family's on the right, the coaches' on the left), with a reply box pinned at the
bottom (**Ctrl+Enter** sends; unsent text is kept for each message).
**Archive** and **Delete** are at the top of an open message (or right-click a
row). They only change that family's inbox, and coaches keep their copy. A
parent with more than one player sees only the player picked in the switcher at
the top.

**Attachments.** Under the message box, **Attach a photo or PDF** adds one file
(JPG, PNG, GIF, WebP or PDF, up to 10 MB), and **Add from Resources** links up to
five items from the Resources page. Families open both from the message
(Preview, Download, or the resource's own preview). A linked resource is only shown to families it
is shared with, so share it from Resources first; the composer marks the ones
that aren't shared yet. Emails and texts never carry the file: they name it and
say to sign in to the team app to open it. Deleting a message deletes its file.

**Editing a sent message.** **Edit** on an open message changes its text. The
coach can edit any message; other staff can edit the ones they sent. Everyone who
can see the message gets the new text with an *edited* time next to the date.
Emails and texts already sent are not resent or changed, and who has read the
message stays as it was. Progress report messages can't be edited, and the
audience and attachments stay as sent (send a new message to change those).

**Families can reply.** On a player's (or parent's) login, each message has a
reply box. Replies are private: only coaches and staff see them, never other
families. Coaches answer in the same thread, which marks it new again for that
family.

**Families can start a conversation.** On a player's or parent's login, **Write to
a coach** (top right of Messages) opens a composer in the right-hand pane and
sends a private message; after sending, the new conversation is selected with a
*Sent.* note. It goes to the head
coach by default: the main coach login and any staff whose role is Head Coach
or Co-Head Coach on that player's team. To let families write to someone else,
the head coach ticks **Families can message this person directly** when adding
or editing that person under **Team & Staff → Staff** (they need a login so they
can answer); families then choose who to write to. Only the main coach and the
person it was sent to see the conversation, not the rest of the staff. It shows
up on the Messages page as **From a family** with **Needs reply**, and the
answer appears in the family's inbox, and the family's reply box appears under it once a coach has answered (until then the row says **Waiting for an answer**). Each player can start up to 10 a day.

**New-reply badges.** When a family replies or starts a conversation, a number
appears on the Messages icon (top bar and menu) and a yellow **N new** tag on
that conversation, for each coach and staff member separately. Each family's
thread clears on its own when you open it (the **New** line in the conversation
stays while it's open); other threads on the same announcement keep their tags.
**Mark all read** clears every tag at once. Your own replies never count, and
replies from before this feature was added don't show up.

**Waiting on a reply.** While any family conversation has a family message as
its latest word, the Messages icon in the top bar turns red and shows how many
are waiting. Opening the thread doesn't clear it; a coach or staff reply does.
Read-only staff, who can't reply, keep the new-reply count instead.

### Team channel

**Messages → Team** (the second tab, for staff and families) is one group chat
per team: families, players (on their own logins), the coach and the staff who
cover that team all see it and can post. It's in-app only; nothing is emailed or
texted.

- **The stream.** Newest at the bottom and grouped by day. A run of posts from
  the same person within a few minutes shares one name line, which shows a tag:
  **Coach** (the coach login and staff whose role has "coach" in it),
  **Staff · Manager** (other staff, with their access level), **Parent of Ava
  #21** or **Player**. Your own posts are on the right in orange. On this tab
  the list pane goes away and the stream uses the full width; on a phone the
  folder tabs stay visible.
- **Posting.** Type in the box at the bottom (**Ctrl+Enter** sends, up to 2,000
  characters) and use the paperclip for one photo or PDF (up to 10 MB, the same
  upload as messages). The line under the box reminds you that everyone on the
  team sees it. Each person can post 20 times in 10 minutes. Read-only staff can
  read but not post or moderate.
- **Each post** shows a small toolbar on hover (tap a post on a phone): **Copy
  text** and **…** for more: **Reply privately** (staff open a new message to
  that family; families open **Write to a coach**), **Edit** your own post,
  **Pin to the top** and **Delete for everyone**. Anyone can delete their own
  posts. Right-click works too.
- **Moderation.** The coach and *Full* or *Manager* staff on the team can
  delete any post, pin one post (shown in a banner under the header, with
  **View** to jump to it; a pin button on phones) and **Turn off posting for
  this family** from a family's post. A muted family still reads the channel;
  their box is replaced by *Posting is turned off for your family by the coach*
  and a **Write to a coach** button. Staff see a **1 muted** button in the
  header (click it to turn posting back on) and a staff-only line in the stream
  for each deletion and mute, with **Turn back on**. The server enforces all of
  this, and posting, edits, deletions, mutes and pins are recorded in Site
  Admin → Support → Activity.
- **Unread.** Each person's place in each channel is saved on the server. The
  Team tab shows the unread count in red and a **New** line marks the first
  post you hadn't seen; opening the tab marks it read. For families the
  Messages icon also counts unread channel posts. For coaches and staff the
  Messages icon keeps showing only conversations waiting on a reply (or new
  family replies), so team chatter never looks urgent; the channel's count is
  on the Team tab.
- **Several teams.** Staff who cover more than one team (and the coach) pick
  the team from the channel name (**Thunder 12U ▾**), which shows how many new
  posts the other teams have. A parent of players on different teams sees the
  team of the player picked in the switcher.
- **Seasons.** A team is one season, so a new season (Team & Staff → **New
  season**) starts with an empty channel; the past season's channel is
  kept and read-only for its families, and **Undo new season** moves posts back.
  Each team keeps its latest 1,000 posts. Channel posts live in the data file
  (and its backups) with their files in `message_files`, like messages.
- **Refresh.** The page checks for new posts every minute (for families too),
  without jumping: it only scrolls to the bottom if you were already there or
  just posted, and waits while you are typing.

### Email and text notifications

Tick **Also email or text families** when sending to players to also send the
message to family contacts who opted in (**By email** and **By text** on each
contact; only tick texts if the family agreed to get them). Progress reports
sent from **Reports** use the same email and texting.

Set them up in **Site Admin → Email & texting** (Site admins only):

- **Email.** Pick your provider, enter the email address and password, and
  click **Send test email**. Gmail needs an *app password*: turn on 2-Step
  Verification in your Google Account, create one at
  myaccount.google.com/apppasswords, and paste the 16-letter code. Yahoo and
  iCloud also need app passwords. For other providers choose **Other** and
  enter the SMTP server and port under **Server settings**.
- **Texting** goes through [Twilio](https://www.twilio.com). Sign up, buy a
  phone number, and copy the Account SID and Auth Token from the Twilio
  Console. A Messaging Service SID (`MG…`) also works in place of the phone
  number. US carriers only deliver texts from numbers registered for A2P 10DLC
  (or toll-free verification), which you do in the Twilio Console.

Passwords and tokens are saved in the data file on this computer and are never
sent back to the browser; leave the box blank to keep the saved one.
**Turn off email** / **Turn off texting** remove them.

You can instead set these before starting CutNine (settings saved in Site Admin win):

| Setting | What it is |
| --- | --- |
| `CUTNINE_SMTP_HOST` | Mail server, e.g. `smtp.gmail.com` |
| `CUTNINE_SMTP_PORT` | `587` (default, STARTTLS) or `465` (SSL) |
| `CUTNINE_SMTP_USER` / `CUTNINE_SMTP_PASSWORD` | Mail login (for Gmail, an app password) |
| `CUTNINE_SMTP_FROM` | The From address (defaults to the user) |
| `CUTNINE_TWILIO_SID` / `CUTNINE_TWILIO_TOKEN` | Twilio account SID and auth token |
| `CUTNINE_TWILIO_FROM` | Your Twilio phone number, e.g. `+15551234567` |

Texts need a mobile number with 10 digits (US) or a `+` country code. The sent
message shows how many emails and texts went out and any that failed.

**Who gets the reply.** Every email is sent from the one mailbox set up above,
since mail providers only let you send from the address you sign in with. When
a staff member with an email on their staff profile writes a message or
reminder, or confirms a payment, the email's Reply-To is their address, so a
family that hits Reply reaches that coach rather than the shared mailbox.
Tryout letters reply to the signature email on the template. Messages from the
main coach login reply to the sending mailbox. Emails also link to the right
page of the app (Messages, Reminders or Fees) when CutNine has a public address: a
running public link or `CUTNINE_PUBLIC_URL`.

**Bounced email.** A typo on a real domain (say `chirs@gmail.com`) is accepted
when it's sent and only comes back later as a "couldn't deliver" email. Once
an hour CutNine reads the sending mailbox with the same app password (Gmail,
Yahoo, iCloud and AOL; not Outlook or Microsoft 365 yet) and matches each bounce
to the email it answers. It only reads: bounces stay in the mailbox, unread.
That email then shows as failed on the message, reminder, fee notice or tryout
letter, with the reason. When the mailbox doesn't exist, the contact's email
gets a **Bounced** tag and CutNine stops sending to it until the address is changed
on the contact or **Allow again** is pressed. **Site Admin → Email & texting →
Bounced email** shows the last check, recent bounces and the skipped addresses,
with a **Check now** button.

## Team store and Fundraising

Two pages in the sidebar:

- **Team store** (shopping bag): links to order uniforms and spirit wear,
  equipment, workout and training gear, or anything else players need. Each
  link can have a price, an *Order by* date (shown in orange during the last
  week, then marked closed) and details for families.
- **Fundraising** (dollar sign): team fundraisers with a goal, the amount raised so
  far (shown as a progress bar), start and end dates and a donation or order
  link.

Choose **Who sees it** for every entry: everyone in the organization, all
softball (or baseball) players, or the teams you tick (**Choose teams…**).
Fundraisers always go to the teams you tick, so one fundraiser, such as
Superbowl Squares, can be shared by several teams instead of being made once
per team. **Select all** ticks every team. A shared fundraiser has one goal and
one *Raised so far* total for everyone, and **Notify** and reminders go to the
players on every ticked team. Players only see entries for their own sport and
team, and new ones show a *New* badge. Tick **Notify** when adding, or use
**Notify** on a card later, to send a note to the Messages inbox of exactly
those players, so families who sign in with the player's login see it too. Staff
limited to some teams can post only for their teams, and can see a shared
entry but only change one whose teams are all theirs.

**Notify one player.** When someone joins mid-season, choose **Notify one
player** from a card's right-click (or ⋯) menu, or pick **One player** under
**Who** in the Notify dialog. Pick the player (anyone who can see the entry;
those who have already opened it are marked) and add an optional note. It goes
to that player's inbox right away and doesn't change the card's "last
notified" count.

**Save, notify later and reminders.** Click **Save draft** to keep an entry
hidden from players until you click **Post now**. Under **Tell players**,
choose to message them right away, **later** at a date and time you pick (a
draft is posted automatically at that time), or not at all. Add **Reminders**
at any times, or with the *3 days before* and *1 day before* buttons, which use
the fundraiser's end date or the item's order-by date. Reminders land in each
player's Reminders inbox. The app checks for due notices every minute while
it's running. Reminders after a fundraiser has ended are skipped.

**Duplicate.** For items that are nearly the same (the youth and adult
versions of a jersey, say), right-click a card or use its ⋯ menu and choose
**Duplicate**. The copy is saved as a draft called "… (copy)" right after the
original, with the same details, audience and photo (and logo, for fundraisers),
and its edit dialog opens so you can change what's different before posting.
Who has seen it, notices already sent, scheduled notices and reminders, and a
fundraiser's amount raised are not copied.

**Photos.** Add an optional **Photo** of the item (or of what a fundraiser is
selling) in the add or edit dialog; it shows across the top of the card for
coaches and players. JPEG, PNG, WebP and GIF files up to 8 MB are accepted, and
they are kept in a `store_files` folder next to the data file (not in the
automatic backups).

**Fundraiser logos.** When a fundraiser gets a link, the app looks for the
organization's logo or icon on that site a few seconds after you save and shows
it on the card (otherwise the card shows the site's first letter). Logos are
saved in `store_files/logos` next to `data.json`; use **Refresh logo** in the
card's ⋯ menu to look again. Only public sites are checked, never addresses on
your home network.

## Social posts and newsletters

The **Social** page (megaphone in the sidebar, staff only) is where you write a
post or newsletter once and send it everywhere it needs to go.

- Click **New post** or **New newsletter**. Start from a template (game recap,
  player shout-out, upcoming event, fundraiser, tryouts or ad, monthly
  newsletter) or write your own. Add a link, hashtags and an optional image
  (JPEG, PNG, WebP or GIF up to 8 MB, kept in a `social_files` folder next to
  the data file).
- Under **Where it goes**, tick **In the app** and choose **Who gets it**:
  players, families and staff; players and families; or staff only, for all
  teams or one team. It lands in their Messages inbox (families who sign in
  with the player's login see it too). Also tick any of **Facebook**,
  **Instagram**, **TikTok**, **X** and **LinkedIn** for public posts and
  general advertising.
- **Save draft** keeps it for later. **Save and send** sends the in-app copy
  right away, then opens **Share**.
- **Share** opens each site in a new tab. Facebook, X and LinkedIn share the
  link (X gets the text too and is cut to 280 characters). For Instagram and
  TikTok the caption is copied for you; use **Download image** and upload it
  in their app. Each site is ticked off on the card once you've shared it.

### Social accounts

The **Accounts** card at the top of the Social page lists the club's and
teams' pages and profiles. Click **Add account**, pick the site, the team (or
**Whole club**), and give it a name and handle.

- When you write a post, **Post as** under **Where it goes** lets you choose
  which accounts it goes out from. A team's own accounts are picked for you
  when you choose that team; otherwise the only account on a site is picked.
- In **Share**, each chosen account gets its own row. Accounts that aren't
  connected open the site and remind you which account to be signed in to.
- **Connecting** an account lets the app post for you with **Post now**:
  - **Facebook Page:** the Page ID and a long-lived Page access token with
    `pages_manage_posts` (from a free app at developers.facebook.com). The
    image is posted too.
  - **X:** the API key and secret plus an access token and secret with read
    and write access (from developer.x.com). Posts text and link; no image.
  - **LinkedIn:** an access token with `w_member_social` (or
    `w_organization_social`) and the author URN, such as
    `urn:li:organization:12345`.
  - Instagram and TikTok don't allow this kind of posting, so they're always
    shared by hand.
- Keys are saved in the data file and never sent back to the browser; leave
  a key blank when editing to keep it, or tick **Disconnect** to remove them.
  If a site rejects a post, the reason shows on the account and in Share.
- Only admins add, connect or remove accounts. Other staff can post from any
  club account or account for their own teams.

Only post players' names or photos publicly with their family's permission.
Staff limited to some teams can send in-app posts only to their teams.

## Sync the GameChanger schedule

GameChanger has no API, but it can share a team's schedule as a calendar
subscription link (the kind phone calendars subscribe to). CutNine reads that link:

1. In the GameChanger app, open the team's **Schedule**, choose the option to
   sync or subscribe to your calendar, and copy the link (it usually starts with
   `webcal://`).
2. In CutNine, open **Site Admin → Calendar sync** and click **Add a calendar**.
3. Pick the team or age group, paste the link, and click **Add calendar**.

Add one calendar for each team or age group in GameChanger. A team can have more
than one (for example league games and a tournament team), and a game that
appears on two of the same team's calendars is only added once. The tab shows
every calendar grouped by team, with when it last synced, what changed and any
error, and lets you **Sync**, **Pause**, **Edit** (rename it, replace the link
or move it to another team) or **Remove** each one. Removing a calendar asks
whether to keep its games as ordinary, editable events or delete them.
Calendars for a past-season team aren't synced; edit them to point at the new
season's team.

For a team with a single calendar you can also click **Schedule** on the team in
**Team & Staff** and paste the link there.

Choose how often calendars sync under **Automatic sync** (every 1, 3, 6, 12 or
24 hours, or off; the default is every 3 hours, or
`CUTNINE_CALENDAR_SYNC_HOURS` if set). **Sync all now** syncs every calendar at
once, and coaches can click **Sync GameChanger** on the Schedule page at any
time. A calendar that fails shows the error on the tab and in the
**Site Admin → Support** health checks. Games are
matched by GameChanger's own ID, so changed times or fields update in place
instead of being duplicated. Synced games are read-only in CutNine; change them in
GameChanger. A future game that disappears from GameChanger stays on the
Schedule marked **Cancelled** (and can then be deleted). **Remove link** in
the team's Schedule window stops syncing all of that team's calendars and turns
the games already brought in into ordinary, editable events.

You can also upload a downloaded `.ics` calendar file from the same window. That
is a one-time copy: it adds and updates games but never marks missing ones
cancelled, so upload again if the schedule changes.

## Tests

```bash
python3 -m unittest discover -s tests -v
```
