# -*- coding: utf-8 -*-
"""Escribe los guiones (JSON) de los reels con voz. Cada uno se arma con:
    python ../scripts/generar_reel.py <guion>.json      (desde video/reels)
"""
import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
CIERRE = {'tag': 'Tu celu viejo, panel de tu compu'}

R = {}
R['tablero'] = {
    'id': 'reel-tablero', 'voz': 'voz/A-tablero.mp3', 'transcripcion': 'voz/tx-A-tablero/transcript.json', 'capturas': 'capturas/A',
    'frases': ['¡Tu celu viejo ahora es un tablero!', 'Lo armás a tu gusto: hay veinte widgets.',
               '¿La compu anda lenta? Ves qué la traba, y lo cerrás desde el celu.', 'Tu agenda, siempre a la vista.',
               'Y cuánto te queda del plan de Claude Code.', 'Es gratis. ¡Link en la bio!'],
    'beats': [
        {'titulo': ['TU CELU VIEJO', 'AHORA ES UN', '*TABLERO*'], 'pantalla': 'tablero.png', 'cam_inicio': 'r_rend', 'zoom': 1.8, 'cam': 'full', 'cam_en': 3},
        {'titulo': ['ARMALO', 'A TU *GUSTO*'], 'pantalla': 'tablero.png', 'cam': 'full',
         'toques': [{'en': 1, 'rect': 'r_edit', 'pantalla': 'editor.png', 'iris': True}, {'en': 7, 'rect': 'r_listo', 'pantalla': 'procs.png'}]},
        {'titulo': ['¿LA COMPU', 'ANDA *LENTA*?'], 'pantalla': 'procs.png', 'cam': 'r_procs',
         'toques': [{'en': 10, 'rect': 'r_kill', 'pantalla': 'armed.png'}]},
        {'titulo': ['TU AGENDA,', 'A LA *VISTA*'], 'pantalla': 'armed.png', 'cam': 'r_agenda'},
        {'titulo': ['TU PLAN DE', '*CLAUDE CODE*'], 'pantalla': 'armed.png', 'cam': 'r_claude'}],
    'cierre': CIERRE}
R['ram'] = {
    'id': 'reel-ram', 'voz': 'voz/B-ram.mp3', 'transcripcion': 'voz/tx-B-ram/transcript.json', 'capturas': 'capturas/B',
    'frases': ['¿Qué te está comiendo la RAM?', 'Lo ves desde el celu, ordenado por memoria.', '¡Ahí está el culpable!',
               'Lo cerrás con un toque, y otro para confirmar.', 'Y lo que es de Windows, ni te deja tocarlo.', 'Es gratis. ¡Link en la bio!'],
    'beats': [
        {'titulo': ['¿QUÉ TE ESTÁ', 'COMIENDO', 'LA *RAM*?'], 'pantalla': 'cpu.png', 'cam': 'r_ram', 'zoom': 2.0},
        {'titulo': ['ORDENADO POR', '*MEMORIA*'], 'pantalla': 'cpu.png', 'cam': 'r_card',
         'toques': [{'en': 5, 'rect': 'r_sort', 'pantalla': 'mem.png'}]},
        {'titulo': ['¡AHÍ ESTÁ EL', '*CULPABLE*!'], 'pantalla': 'mem.png', 'cam': 'r_culpable', 'zoom': 2.4},
        {'titulo': ['UN TOQUE', 'Y *CONFIRMÁS*'], 'pantalla': 'mem.png', 'cam': 'r_culpable', 'zoom': 2.4,
         'toques': [{'en': 1, 'rect': 'r_kill', 'pantalla': 'armed.png'}]},
        {'titulo': ['LO DE WINDOWS,', '*PROTEGIDO*'], 'pantalla': 'armed.png', 'cam': 'r_win', 'zoom': 2.4}],
    'cierre': CIERRE}
R['agenda'] = {
    'id': 'reel-agenda', 'voz': 'voz/C-agenda.mp3', 'transcripcion': 'voz/tx-C-agenda/transcript.json', 'capturas': 'capturas/C',
    'frases': ['¿Se te pasan las reuniones?', 'Pegás el link de tu calendario en el panel...', 'y tu agenda queda al lado del teclado.',
               'Te dice cuánto falta para lo próximo.', 'Anda con Google, Outlook o iCloud.', 'Es gratis. ¡Link en la bio!'],
    'beats': [
        {'titulo': ['¿SE TE PASAN', 'LAS *REUNIONES*?'], 'pantalla': 'board.png', 'cam': 'r_next'},
        {'titulo': ['PEGÁS EL LINK', 'DE TU *CALENDARIO*'], 'pantalla': 'ajustes.png', 'cam': 'r_calrow', 'zoom': 2.0,
         'toques': [{'en': 8, 'rect': 'r_save'}]},
        {'titulo': ['TU AGENDA,', '*SIEMPRE* A MANO'], 'pantalla': 'board.png', 'cam': 'r_agenda'},
        {'titulo': ['TE DICE', 'CUÁNTO *FALTA*'], 'pantalla': 'board.png', 'cam': 'r_next'},
        {'titulo': ['GOOGLE, OUTLOOK', 'O *ICLOUD*'], 'pantalla': 'notas.png', 'cam': 'r_nag', 'zoom': 1.8}],
    'cierre': CIERRE}
R['claude'] = {
    'id': 'reel-claude', 'voz': 'voz/D-claude.mp3', 'transcripcion': 'voz/tx-D-claude/transcript.json', 'capturas': 'capturas/D',
    'frases': ['¿Usás Claude Code? Mirá esto.', 'Ves cuánto te queda del plan, en vivo.', 'Le escribís o le dictás desde el celu.',
               'Si te pide permiso, lo aprobás desde acá.', 'Y te avisa cuando termina.', 'Es gratis. ¡Link en la bio!'],
    'beats': [
        {'titulo': ['¿USÁS', '*CLAUDE CODE*?'], 'pantalla': 'board.png', 'cam_inicio': 'r_claude', 'zoom': 2.2, 'cam': 'full', 'cam_en': 3},
        {'titulo': ['CUÁNTO TE QUEDA,', '*EN VIVO*'], 'pantalla': 'board.png', 'cam': 'r_claude', 'zoom': 2.4},
        {'titulo': ['LE ESCRIBÍS', 'O LE *DICTÁS*'], 'pantalla': 'ia.png', 'cam': 'r_prow', 'zoom': 2.2},
        {'titulo': ['LO APROBÁS', '*DESDE EL CELU*'], 'pantalla': 'perm.png', 'cam': 'full', 'toques': [{'en': 5, 'rect': 'r_allow'}]},
        {'titulo': ['Y TE AVISA', 'CUANDO *TERMINA*'], 'pantalla': 'done.png', 'cam': 'r_done', 'zoom': 2.2}],
    'cierre': {'tag': 'Claude Code, en tu celu viejo'}}
R['widgets'] = {
    'id': 'reel-widgets', 'voz': 'voz/E-widgets.mp3', 'transcripcion': 'voz/tx-E-widgets/transcript.json', 'capturas': 'capturas/E',
    'frases': ['Veinte widgets para tu celu viejo.', 'Si programás: Claude, Codex y lo que más consume.',
               'Si estudiás: pomodoro, tareas y agenda.', 'Si jugás: placa de video, internet y volumen.', '¿Cuál armás vos? ¡Link en la bio!'],
    'beats': [
        {'titulo': ['*20 WIDGETS*', 'PARA TU CELU'], 'pantalla': 'editor.png', 'cam_inicio': 'r_off', 'zoom': 1.6, 'cam': 'full', 'cam_en': 2},
        {'titulo': ['SI', '*PROGRAMÁS*'], 'pantalla': 'dev.png', 'cam': 'full', 'cam2': {'en': 2, 'a': 'r_claude', 'zoom': 2.2}},
        {'titulo': ['SI', '*ESTUDIÁS*'], 'pantalla': 'study.png', 'cam': 'full', 'cam2': {'en': 2, 'a': 'r_pomo', 'zoom': 2.2}},
        {'titulo': ['SI', '*JUGÁS*'], 'pantalla': 'gamer.png', 'cam': 'full', 'cam2': {'en': 2, 'a': 'r_gpu', 'zoom': 2.2}}],
    'cierre': {'tag': '¿Cuál armás vos?'}}

for k, v in R.items():
    with open(os.path.join(AQUI, k + '.json'), 'w', encoding='utf-8') as f:
        json.dump(v, f, ensure_ascii=False, indent=1)
print('guiones:', ', '.join(R))
