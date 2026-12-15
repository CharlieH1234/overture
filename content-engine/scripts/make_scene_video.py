"""Animate one still photo into a 9:16 'walk into the sunrise' clip with a headline and a music-player overlay.

Usage: python3 render_sunrise.py <image> <out.mp4> [seconds] [--frames t1,t2,...]
  --frames: write PNG stills at those times (seconds) instead of a video, for checking.

Effects (all procedural, from the one photo):
  camera  slow eased push-in towards the light, with a faint walking bob
  sway    sinusoidal displacement of the canopy (strong at the top, none at the trunks) & a little in the grass
  rays    god rays: the frame's brightest areas radially blurred from the sun, flickering as the leaves move
  sunrise exposure, warmth & ray strength rise over the clip; the sun point drifts up a touch
  motes   dust/pollen drifting in the light
  overlay headline + overview line at the top; frosted music-player card with title, composer,
          a moving progress bar, elapsed/remaining time & player controls
Audio: a near-silent pink-noise track (as make_video.js), so the sound is picked in TikTok.
"""
import sys, subprocess, math, datetime
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
args = [a for a in sys.argv[1:] if not a.startswith('--')]
SRC, OUT = args[0], args[1]
DUR = float(args[2]) if len(args) > 2 else 18.0
STILLS = None
if '--frames' in sys.argv:
    STILLS = [float(x) for x in sys.argv[sys.argv.index('--frames') + 1].split(',')]

TITLE, ARTIST = 'Morning Mood', 'Edvard Grieg · Peer Gynt'
TRACK_LEN = 3 * 60 + 40   # nominal length shown on the player (recordings vary)

SERIF = '/usr/share/fonts/truetype/freefont/FreeSerifItalic.ttf'
SERIF_R = '/usr/share/fonts/truetype/freefont/FreeSerif.ttf'
SANS_B = '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'
SANS = '/usr/share/fonts/opentype/inter/Inter-Regular.otf'

# ---------- source ----------
src = cv2.imread(SRC, cv2.IMREAD_COLOR)
sh, sw = src.shape[:2]
UP = 3.0
big = cv2.resize(src, (int(sw * UP), int(sh * UP)), interpolation=cv2.INTER_CUBIC)
blur = cv2.GaussianBlur(big, (0, 0), 2.0)
big = cv2.addWeighted(big, 1.35, blur, -0.35, 0)          # mild unsharp after upscaling
BH, BW = big.shape[:2]
bigf = big.astype(np.float32) / 255.0

# focal point (the light behind the right-hand tree), in source fractions
FX, FY = 0.70, 0.40
SUN0, SUN1 = (0.80, 0.38), (0.80, 0.34)

# ---------- camera ----------
def ease(u):
    return u * u * (3 - 2 * u)

def camera(t):
    """Return the output->big-source affine: centre (cx, cy) & scale (big px per output px)."""
    u = ease(min(1, max(0, t / DUR)))
    # widest framing that fills 9:16 from the 2:3 source: full height
    s0 = BH / H
    z = 1.0 + 0.20 * u                                      # 20% push-in
    s = s0 / z
    # start centred a little left of the light, end closer to it
    cx0, cy0 = BW * 0.56, BH * 0.50
    cx1, cy1 = BW * FX, BH * (FY + 0.06)
    cx = cx0 + (cx1 - cx0) * u
    cy = cy0 + (cy1 - cy0) * u
    # faint walking bob (about 1.5 output px) & sway of the head
    cy += 1.5 * s * math.sin(2 * math.pi * 0.9 * t)
    cx += 1.0 * s * math.sin(2 * math.pi * 0.45 * t + 1.0)
    # keep the view inside the image
    half_w, half_h = W * s / 2, H * s / 2
    cx = min(max(cx, half_w), BW - half_w)
    cy = min(max(cy, half_h), BH - half_h)
    return cx, cy, s

ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)

def smoothstep(e0, e1, x):
    v = np.clip((x - e0) / (e1 - e0), 0, 1)
    return v * v * (3 - 2 * v)

def frame_at(t):
    cx, cy, s = camera(t)
    sx = cx + (xs - W / 2) * s
    sy = cy + (ys - H / 2) * s
    # 2.5D walk: the near ground (bottom) grows faster than the far trees as the camera moves in
    u = ease(min(1, max(0, t / DUR)))
    depth = smoothstep(0.55, 1.0, sy / BH)
    k = 1 + 0.12 * u * depth
    sx = cx + (sx - cx) / k
    sy = cy + (sy - cy) / k
    fy = sy / BH            # 0 top .. 1 bottom (source fraction)
    fx = sx / BW
    # canopy: strong at the top, fading out by the trunk line (~55% down)
    canopy = 1 - smoothstep(0.18, 0.55, fy)
    grass = smoothstep(0.58, 0.75, fy)
    a = UP * sw / 531.0     # amplitude unit: ~1 source px of the 531-px original
    dx = canopy * a * (2.2 * np.sin(2 * np.pi * (0.23 * t) + fy * 9.0 + fx * 3.0)
                       + 0.9 * np.sin(2 * np.pi * (0.61 * t) + fy * 23.0 + fx * 11.0))
    dy = canopy * a * 0.8 * np.sin(2 * np.pi * (0.37 * t) + fx * 7.0 + 1.3)
    dx += grass * a * 0.7 * np.sin(2 * np.pi * (0.5 * t) + fx * 40.0 + fy * 15.0)
    img = cv2.remap(bigf, sx + dx, sy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return img, (cx, cy, s)

# ---------- rays ----------
def god_rays(img, sun_xy, strength):
    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    lum = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    bright = np.clip((lum - 0.72) / 0.28, 0, 1) ** 1.5
    hx, hy = sun_xy[0] / 4, sun_xy[1] / 4
    acc = np.zeros_like(bright)
    n = 36
    for i in range(n):
        k = 1 - 0.55 * i / n           # scale towards the sun
        M = np.float32([[k, 0, hx * (1 - k)], [0, k, hy * (1 - k)]])
        acc += cv2.warpAffine(bright, M, (bright.shape[1], bright.shape[0])) * (1 - i / n)
    acc /= n * 0.5
    acc = cv2.GaussianBlur(acc, (0, 0), 1.5)
    acc = cv2.resize(acc, (W, H), interpolation=cv2.INTER_CUBIC)
    warm = np.array([0.55, 0.85, 1.0], np.float32)   # BGR: warm gold
    return np.clip(acc, 0, 1.4)[..., None] * warm * strength

# ---------- motes ----------
rng = np.random.default_rng(7)
NM = 70
motes = dict(x=rng.uniform(0, W, NM), y=rng.uniform(H * 0.15, H * 0.8, NM), r=rng.uniform(1.2, 3.4, NM),
             vx=rng.uniform(-6, 10, NM), vy=rng.uniform(-14, -3, NM), ph=rng.uniform(0, 6.28, NM), f=rng.uniform(0.2, 0.7, NM))

def draw_motes(img, rays, t):
    layer = np.zeros((H, W), np.float32)
    for i in range(NM):
        x = (motes['x'][i] + motes['vx'][i] * t + 18 * math.sin(motes['f'][i] * t + motes['ph'][i])) % W
        y = (motes['y'][i] + motes['vy'][i] * t) % H
        tw = 0.55 + 0.45 * math.sin(2.1 * t + motes['ph'][i])
        cv2.circle(layer, (int(x), int(y)), int(round(motes['r'][i])), tw, -1, cv2.LINE_AA)
    layer = cv2.GaussianBlur(layer, (0, 0), 1.6)
    light = np.clip(rays.mean(axis=2) * 2.5, 0.15, 1.0)
    return img + (layer * light)[..., None] * np.array([0.75, 0.92, 1.0], np.float32) * 0.9

# ---------- overlay (static parts drawn once at 2x) ----------
def font(p, n):
    return ImageFont.truetype(p, n)

BAR = (150, 1318, 930)   # progress bar line (x0, y, x1)

GOLD = (242, 193, 78, 255)
COMPOSER, PIECE = 'Grieg', 'Morning Mood'
CXM = W // 2
VIS_Y, BAR_Y, CTRL_Y, TITLE_Y = 950, 1110, 1215, 1330   # all above TikTok's bottom 20% (y < 1536)
BAR_X0, BAR_X1 = 190, 890

def with_shadow(im):
    """RGBA PIL image -> (float RGBA, shadow alpha) with a soft dark halo for legibility on bright light."""
    a = np.array(im)[..., 3].astype(np.float32) / 255
    sh = np.clip(cv2.GaussianBlur(a, (0, 0), 5) * 0.7 + cv2.GaussianBlur(a, (0, 0), 18) * 0.35, 0, 0.7)
    return np.array(im).astype(np.float32) / 255, sh

def player_static():
    S = 2
    im = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    white = (255, 255, 255, 255)
    lw = 4 * S
    cy = CTRL_Y * S
    c = CXM * S
    # play/pause: thin circle with a pause sign
    r = 62 * S
    d.ellipse((c - r, cy - r, c + r, cy + r), outline=white, width=lw)
    d.rounded_rectangle((c - 17 * S, cy - 22 * S, c - 7 * S, cy + 22 * S), 2 * S, fill=white)
    d.rounded_rectangle((c + 7 * S, cy - 22 * S, c + 17 * S, cy + 22 * S), 2 * S, fill=white)
    # previous / next: bar + triangle
    for sgn in (-1, 1):
        x = c + sgn * 175 * S
        tri = [(x + sgn * 14 * S, cy), (x - sgn * 12 * S, cy - 18 * S), (x - sgn * 12 * S, cy + 18 * S)]
        d.polygon(tri, fill=white)
        bx = x + sgn * 16 * S
        d.rounded_rectangle((bx - 3 * S, cy - 18 * S, bx + 3 * S, cy + 18 * S), 2 * S, fill=white)
    # shuffle: two crossing strokes with arrow heads
    x = c - 320 * S
    d.line((x - 22 * S, cy - 13 * S, x + 14 * S, cy + 13 * S), fill=white, width=lw)
    d.line((x - 22 * S, cy + 13 * S, x + 14 * S, cy - 13 * S), fill=white, width=lw)
    d.polygon([(x + 24 * S, cy - 13 * S), (x + 10 * S, cy - 21 * S), (x + 12 * S, cy - 5 * S)], fill=white)
    d.polygon([(x + 24 * S, cy + 13 * S), (x + 10 * S, cy + 21 * S), (x + 12 * S, cy + 5 * S)], fill=white)
    # repeat: rounded loop with an arrow head
    x = c + 320 * S
    d.rounded_rectangle((x - 22 * S, cy - 13 * S, x + 22 * S, cy + 13 * S), 11 * S, outline=white, width=lw)
    d.polygon([(x - 2 * S, cy - 21 * S), (x - 2 * S, cy - 5 * S), (x + 10 * S, cy - 13 * S)], fill=white)
    # title: composer in gold | piece in white
    f = font('/usr/share/fonts/opentype/inter/Inter-Bold.otf', 50 * S)
    parts = [(COMPOSER, GOLD), ('  |  ', white), (PIECE, white)]
    tw = sum(d.textlength(t, font=f) for t, _ in parts)
    x = (W * S - tw) / 2
    for t, col in parts:
        d.text((x, TITLE_Y * S), t, font=f, fill=col)
        x += d.textlength(t, font=f)
    return with_shadow(im.resize((W, H), Image.LANCZOS))

def mmss(sec):
    sec = int(sec)
    return f'{sec // 60}:{sec % 60:02d}'

# visualiser: 23 bars, tallest in the middle; procedural (not read from the audio)
NB, BW_, GAP = 19, 12, 13
vrng = np.random.default_rng(11)
VPH = vrng.uniform(0, 6.28, (NB, 3)); VF = vrng.uniform(0.6, 2.2, (NB, 3))
SHAPE = np.exp(-((np.arange(NB) - (NB - 1) / 2) / (NB / 2.6)) ** 2)

def vis_heights(t):
    pulse = 0.65 + 0.35 * max(0.0, math.sin(2 * math.pi * 0.95 * t)) ** 2      # gentle lilting pulse
    lvl = 0.55 + 0.45 * min(1, t / 10)                                        # builds as the sun rises
    n = (np.sin(VF[:, 0] * t * 2 * np.pi + VPH[:, 0]) * 0.5 + np.sin(VF[:, 1] * t * 4.1 + VPH[:, 1]) * 0.3
         + np.sin(VF[:, 2] * t * 7.3 + VPH[:, 2]) * 0.2)
    h = (0.35 + 0.65 * SHAPE) * (0.62 + 0.38 * n) * (0.7 + 0.3 * pulse) * lvl
    return np.clip(h, 0.12, 1.0) * 230

def player_dynamic(t):
    S = 2
    im = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    white = (255, 255, 255, 255)
    # visualiser
    hs = vis_heights(t)
    total = NB * BW_ + (NB - 1) * GAP
    x = CXM - total / 2
    for h in hs:
        d.rounded_rectangle(((x) * S, (VIS_Y - h / 2) * S, (x + BW_) * S, (VIS_Y + h / 2) * S), BW_ // 2 * S, fill=white)
        x += BW_ + GAP
    # progress line, knob & times
    frac = t / TRACK_LEN
    xp = BAR_X0 + (BAR_X1 - BAR_X0) * frac
    d.rounded_rectangle((BAR_X0 * S, (BAR_Y - 1.5) * S, BAR_X1 * S, (BAR_Y + 1.5) * S), 2 * S, fill=(255, 255, 255, 120))
    d.rounded_rectangle((BAR_X0 * S, (BAR_Y - 1.5) * S, max(BAR_X0 + 3, xp) * S, (BAR_Y + 1.5) * S), 2 * S, fill=white)
    d.ellipse(((xp - 10) * S, (BAR_Y - 10) * S, (xp + 10) * S, (BAR_Y + 10) * S), fill=white)
    f = font(SANS, 30 * S)
    a = mmss(t); b = mmss(TRACK_LEN)
    d.text(((BAR_X0 - 28) * S - d.textlength(a, font=f), (BAR_Y - 19) * S), a, font=f, fill=white)
    d.text(((BAR_X1 + 28) * S, (BAR_Y - 19) * S), b, font=f, fill=white)
    return with_shadow(im.resize((W, H), Image.LANCZOS))

def over(base, rgba):
    a = rgba[..., 3:4]
    rgb = rgba[..., :3][..., ::-1]           # RGBA (PIL) -> BGR
    return base * (1 - a) + rgb * a

# ---------- compose ----------
PLAYER, PLAYER_SH = player_static()
topgrad = (0.30 * (1 - smoothstep(0, H * 0.36, ys)))[..., None]   # a little shade where Charlie's headline goes
vign = (1 - 0.35 * (((xs - W / 2) / (W * 0.75)) ** 2 + ((ys - H / 2) / (H * 0.75)) ** 2))[..., None]

def render(t):
    img, (cx, cy, s) = frame_at(t)
    u = ease(min(1, t / DUR))
    # sunrise: exposure & warmth up over the clip
    img = img * (0.92 + 0.12 * u)
    img = img * np.array([0.97 - 0.04 * u, 1.0, 1.02 + 0.05 * u], np.float32)
    sun = (SUN0[0] + (SUN1[0] - SUN0[0]) * u, SUN0[1] + (SUN1[1] - SUN0[1]) * u)
    sun_xy = ((sun[0] * BW - cx) / s + W / 2, (sun[1] * BH - cy) / s + H / 2)
    flick = 1 + 0.10 * math.sin(2 * math.pi * 0.31 * t) + 0.05 * math.sin(2 * math.pi * 0.83 * t + 1)
    rays = god_rays(img, sun_xy, (0.35 + 0.30 * u) * flick)
    img = 1 - (1 - np.clip(img, 0, 1)) * (1 - np.clip(rays, 0, 1))   # screen blend
    img = draw_motes(img, rays, t)
    img = img * vign
    img += rng.normal(0, 0.012, (H, W, 1)).astype(np.float32)        # fine grain
    img = np.clip(img, 0, 1)
    img = img * (1 - topgrad)
    # minimal player: shadow halo, then the static controls & title, then the moving visualiser & progress
    dyn, dyn_sh = player_dynamic(t)
    img = img * (1 - np.maximum(PLAYER_SH, dyn_sh)[..., None])
    img = over(img, PLAYER)
    img = over(img, dyn)
    return np.clip(img * 255, 0, 255).astype(np.uint8)

if STILLS:
    for t in STILLS:
        cv2.imwrite(f'{OUT}_{t:05.2f}.png', render(t))
    sys.exit(0)

n = int(DUR * FPS)
ff = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
      '-f', 'lavfi', '-t', str(DUR), '-i', 'anoisesrc=color=pink:amplitude=0.0003:sample_rate=48000,aformat=channel_layouts=stereo',
      '-c:v', 'libx264', '-preset', 'slow', '-crf', '20', '-maxrate', '6M', '-bufsize', '12M',
      '-profile:v', 'high', '-level:v', '4.1', '-pix_fmt', 'yuv420p', '-r', str(FPS),
      '-g', '30', '-keyint_min', '30', '-sc_threshold', '0', '-bf', '2',
      '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
      '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-ac', '2', '-shortest',
      '-map_metadata', '-1', '-map_chapters', '-1', '-metadata', 'creation_time=' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000000Z'),
      '-brand', 'mp42', '-movflags', '+faststart', OUT]
p = subprocess.Popen(ff, stdin=subprocess.PIPE)
for i in range(n):
    p.stdin.write(render(i / FPS).tobytes())
    if i % 90 == 0:
        print(f'frame {i}/{n}', flush=True)
p.stdin.close(); p.wait()
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '1', '-i', OUT, '-frames:v', '1', '-vf', 'scale=270:480', '-q:v', '4', OUT[:-4] + '.jpg'], check=True)
print('done', OUT)
