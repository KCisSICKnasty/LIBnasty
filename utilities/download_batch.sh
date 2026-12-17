#!/bin/bash
cd /d/Claude/Tools/downloads
dl() { echo "GET $2"; curl -sL --max-time 240 -o "$1" "$2" && echo "OK $1 $(stat -c %s "$1")" || echo "FAIL $1"; }
dl Textools-Blender-master.zip "https://github.com/franMarz/TexTools-Blender/archive/refs/heads/master.zip"
dl rokoko-studio-live-blender-master.zip "https://github.com/Rokoko/rokoko-studio-live-blender/archive/refs/heads/master.zip"
dl Materialize_1.78.zip "https://www.boundingboxsoftware.com/materialize/download/Materialize_1.78.zip"
dl xNormal_App-master.zip "https://github.com/loonaticx/xNormal_App/archive/refs/heads/master.zip"
dl TESAnnwyn-0.23beta.zip "http://www.projectmanager.f2s.com/morrowind/downloads/TESAnnwyn-0.23beta.zip"
dl sox-14.4.2-win32.zip "https://gigenet.dl.sourceforge.net/project/sox/sox/14.4.2/sox-14.4.2-win32.zip?viasf=1"
dl FaceFXWrapper.0.41.zip "https://github.com/Nukem9/FaceFXWrapper/releases/download/0.41/FaceFXWrapper.0.41.zip"
dl pwsh_convert_fuz_to_xwm-master.zip "https://github.com/suglasp/pwsh_convert_fuz_to_xwm/archive/refs/heads/master.zip"
echo BATCH-DONE
