import numpy as np
from PIL import Image

# Load image
img_path = '/home/wxm/.gemini/antigravity/brain/2747103a-308d-41c6-8ed3-ffd8a922fba3/.user_uploaded/media_1789106522307.jpg'
im = Image.open(img_path)
arr = np.array(im)
img_h, img_w, _ = arr.shape

# Affine mapping from game (gx, gy) to image (px, py):
# From our regression:
# gx = 0.2834 * px - 147.5
# gy = -0.3807 * py + 95.9
# => px = (gx + 147.5) / 0.2834
# => py = (95.9 - gy) / 0.3807

def game_to_img(gx, gy):
    px = int(round((gx + 147.5) / 0.2834))
    py = int(round((95.9 - gy) / 0.3807))
    return px, py

# Test some points
print("Brussels pixel:", game_to_img(14.0, -2.0))
print("Antwerp pixel:", game_to_img(10.0, 52.0))
print("Dunkirk pixel:", game_to_img(-115.4, 44.8))
