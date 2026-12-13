from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "static" / "icons"

OUTPUT.mkdir(parents=True, exist_ok=True)

LAVENDER = "#8065a7"
CREAM = "#f3eff8"
SAGE = "#58966a"

SIZE = 1024

image = Image.new("RGB", (SIZE, SIZE), LAVENDER)

draw = ImageDraw.Draw(image)

# Inner background

draw.rounded_rectangle(
    (205, 205, 819, 819),
    radius=125,
    fill=CREAM
)

# Roof

draw.line(
    [(280, 490), (512, 300), (744, 490)],
    fill=LAVENDER,
    width=42,
    joint="curve"
)

# House

draw.line(
    [(340, 450), (340, 720),
     (684, 720), (684, 450)],
    fill=LAVENDER,
    width=36,
    joint="curve"
)

# Heart

draw.ellipse(
    (410, 475, 525, 590),
    fill=SAGE
)

draw.ellipse(
    (499, 475, 614, 590),
    fill=SAGE
)

draw.polygon(
    [(415, 550), (609, 550), (512, 660)],
    fill=SAGE
)

# Generate application icon sizes

for size in [192, 512]:

    filename = OUTPUT / f"icon-{size}.png"

    image.resize(
        (size, size),
        Image.Resampling.LANCZOS
    ).save(filename)

    print(f"Created {filename.name}: {size}x{size}")

# Maskable Android icon with extra safe padding

maskable = Image.new("RGB", (SIZE, SIZE), LAVENDER)

inner = image.resize(
    (850, 850),
    Image.Resampling.LANCZOS
)

maskable.paste(inner, (87, 87))

maskable.resize(
    (512, 512),
    Image.Resampling.LANCZOS
).save(OUTPUT / "icon-maskable-512.png")

image.resize(
    (180, 180),
    Image.Resampling.LANCZOS
).save(OUTPUT / "apple-touch-icon.png")

print("All application icons generated successfully.")
