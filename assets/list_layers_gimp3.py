#!/usr/bin/env python

import sys
from gimpfu import *

def export_layers(image_path, output_path):
    image = pdb.gimp_file_load(image_path, image_path)
    def walk_layers(layers, result):
        for layer in layers:
            if pdb.gimp_item_is_group(layer):
                sub_layers = pdb.gimp_item_get_children(layer)
                walk_layers(sub_layers, result)
            else:
                result.append(layer)
    all_layers = []
    walk_layers(image.layers, all_layers)
    with open(output_path, 'w', encoding='utf-8') as out:
        for layer in all_layers:
            name = pdb.gimp_item_get_name(layer)
            offset = pdb.gimp_drawable_get_offsets(layer)
            out.write(f"{name},{offset[0]},{offset[1]}\n")
    pdb.gimp_image_delete(image)

if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit("Usage: list_layers_gimp3.py <image_path> <output_path>")
    export_layers(sys.argv[1], sys.argv[2])
