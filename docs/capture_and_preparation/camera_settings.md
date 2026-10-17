# Camera settings

All 4 cameras use the same settings. Checked 2026-10-13.

## Cameras

| Name | File name | IP | Model | Hardware | Firmware |
|------|-----------|----|-------|----------|----------|
| rgb-cam1 | cam1 | 192.168.1.101 | Reolink P320 | IPC_NT1NA45MP | v3.1.0.5046 |
| rgb-cam2 | cam2 | 192.168.1.102 | Reolink P320 | IPC_NT1NA45MP | v3.1.0.5046 |
| rgb-cam3 | cam3 | 192.168.1.103 | Reolink P320 | IPC_NT1NA45MP | v3.1.0.5046 |
| rgb-cam4 | cam4 | 192.168.1.104 | Reolink P320 | IPC_NT1NA45MP | v3.1.0.5046 |

Login: user `admin`, password in `.env` (`CAMERA_PASSWORD`).
Settings page: `https://192.168.1.10X` in a browser (accept the "Not secure" warning).

## Connect

```
laptop (USB-C to Ethernet) -> router 192.168.1.1 -> D-Link switch -> cam1..cam4
```

The router gives the laptop an address automatically (DHCP). Internet stays on Wi-Fi.

```bash
for i in 101 102 103 104
do
  ping -c 1 -W 1 192.168.1.$i >/dev/null && echo "$i OK" || echo "$i NO"
done
```

## Streams

| Stream | Address end | Quality | Use |
|--------|-------------|---------|-----|
| Clear (main) | `h264Preview_01_main` | 2880 x 1616, 30 fps | Recording |
| Fluent (sub) | `h264Preview_01_sub` | 896 x 512, 10 fps | Watching live |

Full address: `rtsp://admin:<password>@192.168.1.101:554/h264Preview_01_main`

## Watch all 4 live

```bash
CAM_PW='<password>'
for i in 101 102 103 104
do
  ffplay -rtsp_transport tcp -window_title "cam$((i-100))" -x 640 -y 360 \
    "rtsp://admin:$CAM_PW@192.168.1.$i:554/h264Preview_01_sub" &
done
```

Close with `pkill ffplay`. The preview runs about 1 s behind, this is normal.

VLC also works but on Arch needs `vlc-plugin-live555` and `vlc-plugin-ffmpeg`.

## Firmware

All on v3.1.0.5046. Download from reolink.com/download-center, search P320, pick
hardware `IPC_NT1NA45MP`. Upload in System, Maintenance, Update. Never tick
"Reset Configuration".

## Settings

| Page | Setting | Value |
|------|---------|-------|
| Stream (Clear) | Resolution | 2880 x 1616 |
| | Frame rate | 30 fps |
| | Frame rate mode | Constant |
| | Max bitrate | 6144 kbps |
| | I-frame interval | 1x |
| | Encoding | H.264 |
| Display | Watermark | Off |
| | Date and time | Off |
| | Camera name | On, upper left |
| | Anti-flicker | 50 Hz |
| | Day/Night | Color |
| | Brightness, contrast, saturation, sharpness | 128 (default) |
| | Exposure | Auto |
| | White balance | Auto |
| | HDR | Off |
| Light | Infrared | Off |
| Network | IP | Static |
| Date and time | Time zone | GMT+2 with DST |

## Check from the terminal

```bash
CAM_PW='<password>'
for i in 101 102 103 104
do
  curl -sk --max-time 5 "https://192.168.1.$i/cgi-bin/api.cgi?cmd=GetEnc&user=admin&password=$CAM_PW" \
    -d '[{"cmd":"GetEnc","action":0,"param":{"channel":0}}]' | jq -c '.[0].value.Enc.mainStream'
done
```

Other commands: `GetDevInfo`, `GetIsp`, `GetOsd`, `GetImage`, `GetIrLights`, `GetLocalLink`.
