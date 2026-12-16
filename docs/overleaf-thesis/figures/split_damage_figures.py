from pathlib import Path
from PIL import Image, ImageDraw
p=Path(__file__).resolve().parent
for case in (1, 2, 4):
    im=Image.open(p / f'fig_ch4_case{case}_damage_contours.png').convert('RGB')
    left=im.crop((0,160,2170,1540))
    labels=im.crop((0,160,345,1540))
    # Remove the truncated x-axis tick from the original first panel.
    ImageDraw.Draw(labels).rectangle((300,1300,344,1379), fill='white')
    right=im.crop((2170,160,3370,1540))
    scale=im.crop((3370,160,3696,1540))
    for suffix,parts in [('a',(left,scale)),('b',(labels,right,scale))]:
        out=Image.new('RGB',(sum(part.width for part in parts),1380),'white')
        x=0
        for part in parts:
            out.paste(part,(x,0)); x+=part.width
        out.save(p / f'fig_ch4_case{case}_damage_{suffix}.png')
