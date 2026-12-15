# Renders docs/media/wag-explained.mp4. Needs: pip install cairocffi, ffmpeg, Inter and DejaVu Sans Mono fonts.
# Run: python render.py && ls scenes/*.mp4 | sed "s/^/file '/;s/$/'/" > list.txt && ffmpeg -f concat -safe 0 -i list.txt -c copy -movflags +faststart wag-explained.mp4
"""Render 'WAG explained' as one MP4 per scene. Usage: python render.py [scene_index ...] [--still t]"""
import math
import os
import subprocess
import sys

import cairocffi as cairo

W, H, FPS = 1280, 720, 30
OUT = os.path.join(os.path.dirname(__file__), "scenes")
os.makedirs(OUT, exist_ok=True)

BG = (0.059, 0.090, 0.165)
PANEL = (0.118, 0.161, 0.255)
TEXT = (0.945, 0.957, 0.973)
MUTED = (0.580, 0.639, 0.722)
RED = (0.937, 0.333, 0.333)
GREEN = (0.204, 0.827, 0.600)
C = {
    "wip": (0.655, 0.545, 0.980),
    "agent": (0.176, 0.831, 0.749),
    "as": (0.984, 0.749, 0.141),
    "mcp": (0.376, 0.647, 0.980),
    "admin": (0.957, 0.447, 0.714),
}
SANS, MONO = "Inter", "DejaVu Sans Mono"


# --- helpers -------------------------------------------------------------------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def win(t, start, dur):
    """0..1 progress of an animation that runs from start for dur seconds."""
    return ease((t - start) / dur)


def rgba(ctx, col, a=1.0):
    ctx.set_source_rgba(col[0], col[1], col[2], a)


def rrect(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def text(ctx, s, x, y, size, col=TEXT, a=1.0, weight="normal", align="left", font=SANS):
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if weight == "bold" else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    ext = ctx.text_extents(s)
    if align == "center":
        x -= ext[4] / 2
    elif align == "right":
        x -= ext[4]
    rgba(ctx, col, a)
    ctx.move_to(x, y)
    ctx.show_text(s)
    return ext[4]


def node(ctx, cx, cy, label, sub, col, a=1.0, w=210, h=96, glow=0.0, crossed=0.0):
    if a <= 0:
        return
    x, y = cx - w / 2, cy - h / 2
    if glow > 0:
        rrect(ctx, x - 6, y - 6, w + 12, h + 12, 20)
        rgba(ctx, col, 0.25 * glow * a)
        ctx.fill()
    rrect(ctx, x, y, w, h, 14)
    rgba(ctx, PANEL, a)
    ctx.fill_preserve()
    rgba(ctx, col, a)
    ctx.set_line_width(2.5)
    ctx.stroke()
    text(ctx, label, cx, cy - 4, 21, col, a, "bold", "center")
    text(ctx, sub, cx, cy + 22, 14, MUTED, a, align="center")
    if crossed > 0:
        rrect(ctx, x, y, w, h, 14)
        rgba(ctx, RED, crossed * a); ctx.set_line_width(3.5); ctx.stroke()
        bx, by = x + w, y
        rgba(ctx, RED, crossed * a); ctx.arc(bx, by, 16, 0, 2 * math.pi); ctx.fill()
        rgba(ctx, BG, crossed * a); ctx.set_line_width(3.5)
        ctx.move_to(bx - 6, by - 6); ctx.line_to(bx + 6, by + 6)
        ctx.move_to(bx + 6, by - 6); ctx.line_to(bx - 6, by + 6); ctx.stroke()


def arrow(ctx, x1, y1, x2, y2, col, p=1.0, a=1.0, width=3, dash=False):
    if p <= 0 or a <= 0:
        return
    xe, ye = x1 + (x2 - x1) * p, y1 + (y2 - y1) * p
    rgba(ctx, col, a)
    ctx.set_line_width(width)
    if dash:
        ctx.set_dash([8, 6])
    ctx.move_to(x1, y1); ctx.line_to(xe, ye); ctx.stroke()
    ctx.set_dash([])
    ang = math.atan2(y2 - y1, x2 - x1)
    ctx.move_to(xe, ye)
    ctx.line_to(xe - 13 * math.cos(ang - 0.45), ye - 13 * math.sin(ang - 0.45))
    ctx.line_to(xe - 13 * math.cos(ang + 0.45), ye - 13 * math.sin(ang + 0.45))
    ctx.close_path(); ctx.fill()


def pill(ctx, cx, cy, s, col, a=1.0, size=15, font=SANS):
    if a <= 0:
        return
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    w = ctx.text_extents(s)[4] + 26
    rrect(ctx, cx - w / 2, cy - 16, w, 32, 16)
    rgba(ctx, col, a)
    ctx.fill()
    text(ctx, s, cx, cy + size * 0.36, size, BG, a, "bold", "center", font)


def caption(ctx, s, t, start, end, sub=None):
    a = clamp((t - start) / 0.35) * clamp((end - t) / 0.35)
    if a <= 0:
        return
    rrect(ctx, 90, 600, W - 180, 86 if sub else 62, 14)
    rgba(ctx, (0, 0, 0), 0.45 * a)
    ctx.fill()
    text(ctx, s, W / 2, 640, 24, TEXT, a, "bold", "center")
    if sub:
        text(ctx, sub, W / 2, 671, 17, MUTED, a, align="center")


def header(ctx, s, a=1.0):
    text(ctx, s, 60, 70, 30, TEXT, a, "bold")
    rgba(ctx, C["as"], a)
    ctx.rectangle(60, 84, 60, 4); ctx.fill()


def scene_fade(ctx, t, dur, fin=0.4, fout=0.4):
    a = min(clamp(t / fin), clamp((dur - t) / fout))
    if a < 1:
        rgba(ctx, BG, 1 - a)
        ctx.paint()


# --- scenes --------------------------------------------------------------------
def s_title(ctx, t, d):
    text(ctx, "WORKLOAD AUTHORIZATION GRANT", W / 2, 290, 22, C["as"], win(t, 0.2, 0.6), "bold", "center")
    text(ctx, "Single sign-on for AI agents", W / 2, 360, 54, TEXT, win(t, 0.5, 0.7), "bold", "center")
    text(ctx, "How WAG gives every agent its own identity, instead of a shared API key",
         W / 2, 410, 21, MUTED, win(t, 1.0, 0.7), align="center")
    text(ctx, "Identity Dojo  ·  identitydojo/wag-sample", W / 2, 640, 17, MUTED, win(t, 1.4, 0.7), align="center")


def s_problem(ctx, t, d):
    header(ctx, "The problem: one key, many agents", win(t, 0, 0.5))
    names = ["Triage agent", "Fixer agent", "Report agent"]
    for i, n in enumerate(names):
        y = 210 + i * 120
        node(ctx, 230, y, n, "agent", C["agent"], win(t, 0.3 + i * 0.15, 0.5), w=200, h=80)
        arrow(ctx, 335, y, 560, 330, MUTED, win(t, 1.0 + i * 0.1, 0.6), win(t, 1.0, 0.3))
    pill(ctx, 455, 330, "sk-helpdesk", RED, win(t, 1.6, 0.4), font=MONO)
    node(ctx, 680, 330, "MCP server", "tickets", C["mcp"], win(t, 0.6, 0.5), w=220)
    # audit log
    la = win(t, 2.6, 0.5)
    rrect(ctx, 830, 230, 390, 200, 12); rgba(ctx, PANEL, la); ctx.fill()
    text(ctx, "AUDIT LOG", 850, 262, 14, MUTED, la, "bold")
    text(ctx, "sk-helpdesk  closed #101", 850, 300, 17, TEXT, la, font=MONO)
    text(ctx, "sk-helpdesk  read #102", 850, 330, 17, TEXT, la, font=MONO)
    text(ctx, "Which agent was it?", 850, 390, 22, RED, win(t, 3.4, 0.5), "bold")
    caption(ctx, "A shared secret means no per-agent audit trail,", t, 4.0, d,
            "no way to cut off one agent, and a key that never stops needing rotation.")


SLOTS = {"wip": 170, "agent": 490, "as": 810, "mcp": 1120}
NY = 300


def parties(ctx, t, appear=None, glow=None, crossed=0.0, alpha=1.0):
    meta = {"wip": ("WIP", "agent's platform"), "agent": ("Agent", "the workload"),
            "as": ("Authz server", "your company"), "mcp": ("MCP server", "the tools")}
    for i, k in enumerate(["wip", "agent", "as", "mcp"]):
        a = alpha * (1.0 if appear is None else win(t, appear + i * 0.35, 0.5))
        node(ctx, SLOTS[k], NY, *meta[k], C[k], a, glow=(glow or {}).get(k, 0.0),
             crossed=crossed if k == "agent" else 0.0)


def s_parties(ctx, t, d):
    header(ctx, "Four parties", win(t, 0, 0.5))
    parties(ctx, t, appear=0.4)
    lines = [
        ("wip", "Names each agent", "and signs its WAGs"),
        ("agent", "Gets a WAG and swaps", "it for an access token"),
        ("as", "Trusts the WIP once,", "then decides access"),
        ("mcp", "Accepts ordinary", "access tokens"),
    ]
    for i, (k, l1, l2) in enumerate(lines):
        a = win(t, 2.0 + i * 0.35, 0.5)
        text(ctx, l1, SLOTS[k], 395, 16, TEXT, a, align="center")
        text(ctx, l2, SLOTS[k], 418, 16, TEXT, a, align="center")
    caption(ctx, "Like SSO: the platform vouches for the agent, and apps trust the platform.", t, 4.0, d)


def s_register(ctx, t, d):
    header(ctx, "Step 0: register the platform once", win(t, 0, 0.5))
    parties(ctx, t, glow={"as": win(t, 1.0, 0.5), "wip": win(t, 2.4, 0.5)})
    node(ctx, SLOTS["as"], 500, "AS admin", "one time", C["admin"], win(t, 0.4, 0.5), w=180, h=70)
    arrow(ctx, SLOTS["as"], 463, SLOTS["as"], 352, C["admin"], win(t, 0.9, 0.6))
    pill(ctx, SLOTS["as"] + 175, 410, 'issuer + tenant', C["admin"], win(t, 1.3, 0.4))
    # AS fetches keys from WIP (curved feel: dashed line above)
    p = win(t, 2.2, 1.0)
    arrow(ctx, SLOTS["as"] - 110, 240, SLOTS["wip"] + 110, 240, C["wip"], p, dash=True)
    pill(ctx, (SLOTS["as"] + SLOTS["wip"]) / 2, 210, "fetch keys via discovery", C["wip"], win(t, 2.8, 0.4))
    caption(ctx, "No agent is ever registered. New agents are accepted on first use,", t, 3.6, d,
            "and the AS's own policy decides what each one may do.")


FLOW = [
    # (start, from, to, label, colour, caption, sub)
    (0.6, "agent", "mcp", "call, no token", MUTED, "1  The agent calls the MCP server and gets 401.",
     "The challenge points to the server's metadata, which names its authorization server."),
    (5.2, "agent", "wip", "WAG for aud = AS", C["wip"], "2  It asks its own platform for a WAG addressed to that AS.",
     "Signed JWT, typ oauth-wag+jwt, valid for about 45 seconds."),
    (9.8, "agent", "as", "jwt-bearer + WAG + resource", C["as"], "3  It sends the WAG to the AS token endpoint.",
     "No client_id, no client secret. The signed grant is the proof."),
    (14.4, "as", "agent", "access token (aud = MCP)", GREEN, "4  The AS checks it and returns an access token.",
     "Registered issuer, keys, typ, aud, expiry, single use, then policy. No refresh token."),
    (19.0, "agent", "mcp", "Bearer token", GREEN, "5  The agent calls the tools with that token.",
     "The MCP server needs no WAG code at all. Each action is logged per agent."),
]


def s_flow(ctx, t, d):
    header(ctx, "The grant exchange", 1.0 if t > 0.5 else win(t, 0, 0.5))
    active = None
    for i, (st, a, b, label, col, cap, sub) in enumerate(FLOW):
        end = FLOW[i + 1][0] if i + 1 < len(FLOW) else d
        if st <= t < end:
            active = (a, b)
        caption(ctx, cap, t, st, end - 0.1, sub)
    parties(ctx, t, glow={k: 1.0 for k in (active or ())})
    for i, (st, a, b, label, col, cap, sub) in enumerate(FLOW):
        end = FLOW[i + 1][0] if i + 1 < len(FLOW) else d
        if not (st <= t < end + 0.0):
            continue
        x1, x2 = SLOTS[a], SLOTS[b]
        dirn = 1 if x2 > x1 else -1
        y = NY - 75 if i % 2 == 0 else NY + 75
        sx, ex = x1 + dirn * 10, x2 - dirn * 10
        p = win(t, st + 0.3, 1.0)
        arrow(ctx, sx, y, ex, y, col, p)
        rgba(ctx, col, 0.5 * win(t, st + 0.3, 0.3))
        ctx.set_line_width(2)
        ctx.move_to(sx, NY - 48 * (1 if y < NY else -1)); ctx.line_to(sx, y); ctx.stroke()
        pill(ctx, (sx + ex) / 2, y - 26 if y < NY else y + 26, label, col, win(t, st + 1.0, 0.4),
             size=14, font=MONO if "jwt" in label or "aud" in label else SANS)
        if i == 0:  # 401 bounce back
            pb = win(t, st + 1.8, 0.8)
            arrow(ctx, ex, NY + 75, sx, NY + 75, RED, pb)
            pill(ctx, (sx + ex) / 2, NY + 101, "401 + resource_metadata", RED, win(t, st + 2.3, 0.4), 14, MONO)


def s_anatomy(ctx, t, d):
    header(ctx, "Inside a WAG", win(t, 0, 0.5))
    a = win(t, 0.3, 0.6)
    rrect(ctx, 80, 120, 640, 440, 14); rgba(ctx, PANEL, a); ctx.fill()
    rows = [
        ('{ "typ": "oauth-wag+jwt", "alg": "ES256" }', C["as"]),
        ("", None),
        ('"iss": "https://wip.example/issuers/acme"', C["wip"]),
        ('"sub": "wimse://.../agent/agent_7f3a"', C["agent"]),
        ('"aud": "https://auth.company.example"', C["as"]),
        ('"exp": iat + 45', RED),
        ('"jti": "8287703e..."', MUTED),
        ('"scope": "tickets:read"', C["mcp"]),
        ('"nickname": "Ticket triage"', MUTED),
    ]
    notes = [
        "Only a WAG is accepted, not an ID token",
        "",
        "Must match a registered platform exactly",
        "This agent, forever: opaque, never reused",
        "Good at one authorization server only",
        "A stolen grant is worth seconds",
        "Single use: replays are refused",
        "Platform asks, the AS decides",
        "For humans only, never for access",
    ]
    for i, ((s, col), n) in enumerate(zip(rows, notes)):
        if not s:
            text(ctx, "claims", 110, 170 + i * 44, 14, MUTED, win(t, 0.9, 0.4), "bold")
            continue
        y = 170 + i * 44
        ra = win(t, 0.8 + i * 0.45, 0.4)
        text(ctx, s, 110, y, 17, col, ra, font=MONO)
        text(ctx, n, 760, y, 18, TEXT, ra)
        rgba(ctx, col, 0.6 * ra); ctx.rectangle(740, y - 14, 4, 18); ctx.fill()
    caption(ctx, "Short-lived, single-use, addressed to one AS, and tied to one agent.", t, 5.4, d)


def s_revoke(ctx, t, d):
    header(ctx, "Cut off one agent, not all of them", win(t, 0, 0.5))
    names = [("Triage agent", 200), ("Fixer agent", 330), ("Report agent", 460)]
    hit = win(t, 2.0, 0.5)
    for i, (n, y) in enumerate(names):
        bad = i == 0
        node(ctx, 260, y, n, "agent_7f3a" if bad else "agent_" + ["", "c1a7", "e91b"][i],
             C["agent"], win(t, 0.3, 0.5), w=220, h=80, crossed=hit if bad else 0.0)
        col = RED if bad and hit > 0.5 else GREEN
        arrow(ctx, 375, y, 780, 330, col, win(t, 0.8, 0.6), 0.9 if not (bad and hit > 0.5) else 0.6,
              dash=bad and hit > 0.5)
    node(ctx, 900, 330, "Authz server", "policy", C["as"], win(t, 0.5, 0.5), w=220)
    pill(ctx, 560, 210, "invalid_grant: revoked", RED, win(t, 2.6, 0.4), 14, MONO)
    pill(ctx, 900, 430, "revoke (iss, sub)", C["admin"], win(t, 1.4, 0.4), 15, MONO)
    caption(ctx, "The admin revokes one agent identity. Nothing is rotated; the others keep working.", t, 3.2, d,
            "With no refresh tokens, access ends when its current token expires (minutes).")


def s_outro(ctx, t, d):
    text(ctx, "Build it, then break it", W / 2, 250, 46, TEXT, win(t, 0.2, 0.6), "bold", "center")
    items = ["9 hands-on labs", "Working WIP, authorization server and MCP server",
             "20 attacks the AS must reject"]
    for i, s in enumerate(items):
        a = win(t, 0.8 + i * 0.35, 0.5)
        rgba(ctx, GREEN, a); ctx.arc(420, 312 + i * 44, 6, 0, 2 * math.pi); ctx.fill()
        text(ctx, s, 440, 320 + i * 44, 22, TEXT, a)
    pill(ctx, W / 2, 500, "github.com/identitydojo/wag-sample", C["as"], win(t, 2.2, 0.5), 20, MONO)
    text(ctx, "Built against draft-carleton-workload-authz-grant-02. The spec may still change.",
         W / 2, 600, 16, MUTED, win(t, 2.6, 0.5), align="center")


SCENES = [
    ("title", s_title, 4.0),
    ("problem", s_problem, 9.0),
    ("parties", s_parties, 8.0),
    ("register", s_register, 8.0),
    ("flow", s_flow, 24.0),
    ("anatomy", s_anatomy, 11.0),
    ("revoke", s_revoke, 9.0),
    ("outro", s_outro, 6.0),
]


def draw(fn, t, d, surf):
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    rgba(ctx, BG); ctx.paint()
    fn(ctx, t, d)
    scene_fade(ctx, t, d)


def render(i):
    name, fn, d = SCENES[i]
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    tmp, final = f"{OUT}/{i:02d}-{name}.tmp.mp4", f"{OUT}/{i:02d}-{name}.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "20", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for f in range(int(d * FPS)):
        draw(fn, f / FPS, d, surf)
        surf.flush()
        p.stdin.write(bytes(surf.get_data()))
    p.stdin.close()
    if p.wait() == 0:
        os.replace(tmp, final)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--stills":
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        for spec in args[1:]:
            i, t = spec.split("@")
            name, fn, d = SCENES[int(i)]
            draw(fn, float(t), d, surf)
            surf.write_to_png(f"{OUT}/still-{i}-{t}.png")
    else:
        for i in (map(int, args) if args else range(len(SCENES))):
            render(i)
