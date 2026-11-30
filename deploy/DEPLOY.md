# KrishiRakshak — Always-On Deployment

Goal: one permanent HTTPS link, available any time, from any device, with no
terminal open and automatic recovery after a crash or a reboot.

Three pieces are required. Skipping any one breaks the "always on" part.

1. A machine that stays powered on (the camera must be attached to it)
2. systemd services, so the app and the tunnel start on boot
3. A **named** Cloudflare tunnel, so the URL never changes

---

## Part 1 — The app as a service

```bash
sudo cp deploy/krishirakshak.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now krishirakshak
```

Check it:

```bash
systemctl status krishirakshak
journalctl -u krishirakshak -f        # live logs, Ctrl+C to exit
curl -u farmer:YOURPASSWORD http://localhost:5000/api/status
```

If your user id is not 1000, fix the two `Environment=` lines in the service
file first — `id -u` tells you the real number. Wrong value = no alarm sound.

Useful commands:

| Action | Command |
|---|---|
| Restart after editing config.yaml | `sudo systemctl restart krishirakshak` |
| Stop | `sudo systemctl stop krishirakshak` |
| Disable auto-start | `sudo systemctl disable krishirakshak` |
| Last 100 log lines | `journalctl -u krishirakshak -n 100` |

---

## Part 2 — A permanent URL (named tunnel)

A quick tunnel gets a new random `trycloudflare.com` address every restart.
For a fixed link you need a named tunnel, which needs a domain on Cloudflare.

### 2a. Get a domain

Any cheap registrar works — Cloudflare Registrar, Namecheap, Hostinger.
A `.xyz` is roughly Rs 200/year, a `.com` roughly Rs 900/year.
Add it to Cloudflare (free plan) and point the registrar at Cloudflare's
nameservers. Cloudflare's dashboard walks you through it.

### 2b. Create the tunnel

```bash
cloudflared tunnel login                      # opens a browser, pick your domain
cloudflared tunnel create krishirakshak       # note the tunnel UUID it prints
cloudflared tunnel route dns krishirakshak farm.yourdomain.com
```

### 2c. Config file

```bash
sudo mkdir -p /etc/cloudflared
sudo nano /etc/cloudflared/config.yml
```

Paste this, replacing `<UUID>` and the hostname:

```yaml
tunnel: <UUID>
credentials-file: /root/.cloudflared/<UUID>.json

ingress:
  - hostname: farm.yourdomain.com
    service: http://localhost:5000
  - service: http_status:404
```

Move the credentials where root can read them:

```bash
sudo cp ~/.cloudflared/<UUID>.json /root/.cloudflared/
```

### 2d. Install as a service

```bash
sudo cloudflared service install
sudo systemctl enable --now cloudflared
systemctl status cloudflared
```

Your dashboard is now permanently at `https://farm.yourdomain.com`.

---

## Part 3 — Keep the machine awake

A service that auto-starts is useless if the laptop sleeps.

```bash
# Never sleep or suspend, even with the lid closed
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target

# Ignore the lid
sudo nano /etc/systemd/logind.conf
#   HandleLidSwitch=ignore
#   HandleLidSwitchExternalPower=ignore
sudo systemctl restart systemd-logind

# Turn off GNOME's idle blanking/suspend
gsettings set org.gnome.desktop.session idle-delay 0
gsettings set org.gnome.settings-daemon.plugins.power sleep-inactive-ac-type 'nothing'
```

---

## Checklist

- [ ] `systemctl status krishirakshak` → active (running)
- [ ] `systemctl status cloudflared` → active (running)
- [ ] `systemctl is-enabled krishirakshak cloudflared` → enabled, enabled
- [ ] Password in `config.yaml` changed from the default
- [ ] Reboot the machine, wait 2 minutes, open the link — it should just work
- [ ] Open the link on mobile data, not your home WiFi, to prove it is public

---

## Security, since this is now permanently public

1. **Change the password** in `config.yaml`. The default is a placeholder.
2. Consider **Cloudflare Access** (free for up to 50 users) in front of the
   tunnel for email-PIN or Google login instead of basic auth.
3. Everything is logged — `journalctl -u krishirakshak | grep ALERT`.
4. `events.db` and `static/captures/` grow forever up to `max_snapshots`.
   Back them up if the evidence log matters.

---

## Field deployment note

For an actual farm, a Raspberry Pi 5 (8 GB) is the correct host rather than a
laptop: roughly Rs 8,000-10,000 once, Rs 30-50/month of electricity, silent,
and built to run continuously. Everything in this document applies unchanged —
only `User=` and the paths in the service file need editing. Export the model
to NCNN or ONNX first for usable frame rates on the Pi:

```bash
yolo export model=yolov8s-world.pt format=ncnn
```
