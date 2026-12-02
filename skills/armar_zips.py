# -*- coding: utf-8 -*-
"""Arma los .zip de las skills para subirlos a Agensi (SKILL.md y references/ en la raíz del zip).

    python skills/armar_zips.py
"""
import os
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
for nombre in sorted(os.listdir(AQUI)):
    carpeta = os.path.join(AQUI, nombre)
    if not os.path.isfile(os.path.join(carpeta, 'SKILL.md')):
        continue
    destino = carpeta + '.zip'
    with zipfile.ZipFile(destino, 'w', zipfile.ZIP_DEFLATED) as z:
        for raiz, _, archivos in os.walk(carpeta):
            for a in sorted(archivos):
                completo = os.path.join(raiz, a)
                nombre_zip = os.path.relpath(completo, carpeta).replace(os.sep, '/')
                with open(completo, 'rb') as f:
                    datos = f.read()
                if a.endswith(('.md', '.txt', '.json')):
                    datos = datos.replace(b'\r\n', b'\n')   # saltos de línea de Linux, como en el repo
                z.writestr(nombre_zip, datos)
    print(nombre + '.zip:', [(i.filename, i.file_size) for i in zipfile.ZipFile(destino).infolist()])
