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
    image_path = sys.argv[1] if len(sys.argv) > 1 else r'F:\Claude\Fallout-Baltimore\Map of the Harbor.xcf'
    output_path = sys.argv[2] if len(sys.argv) > 2 else r'D:\Claude\Claude outputs\Harbor_layer_list.txt'
    export_layers(image_path, output_path)
