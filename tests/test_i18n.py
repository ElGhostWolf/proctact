import unittest
from proctact.i18n import set_language, T, L, language
from proctact.benchmark import compare, format_comparison
from pathlib import Path

class LanguageTests(unittest.TestCase):
    def tearDown(self):set_language('es')
    def test_ui_switch(self):
        set_language('es');self.assertEqual(T('Activar optimización'),'Activar optimización')
        set_language('en');self.assertEqual(T('Activar optimización'),'Activate boost');self.assertEqual(T('Detener y restaurar'),'Stop and restore');self.assertEqual(T('Optimizar'),'Optimize')
        self.assertEqual(T('Browser.exe: prioridad restaurada.'),'Browser.exe: priority restored.')
        self.assertEqual(T('3 aplicaciones  ·  Inicio no disponible. Abre el juego para detectarlo.'),'3 applications  ·  Start menu discovery unavailable. Open the game to detect it.')
        self.assertEqual(L('Español','English'),'English');self.assertEqual(T('my-game.exe'),'my-game.exe')
    def test_invalid_locale_fallback(self):
        set_language('xx');self.assertEqual(language(),'es')
    def test_benchmark_localized(self):
        root=Path(__file__).parent.parent
        r=compare(root/'examples'/'before.csv',root/'examples'/'after.csv')
        set_language('es');self.assertIn('FPS promedio',format_comparison(r));self.assertIn('no demuestra causalidad',format_comparison(r))
        set_language('en');self.assertIn('Average FPS',format_comparison(r));self.assertIn('not proof of causation',format_comparison(r))
