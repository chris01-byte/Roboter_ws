"""Die Testhilfen selbst: module_ersetzen behält, was während eines Tests geladen wird."""
import shutil
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

from hilfe import FEHLT, module_ersetzen


class ModuleErsetzen(unittest.TestCase):
    def setUp(self):
        # Ein Paket, das sich wie torch nur einmal je Prozess laden lässt.
        self.ordner = Path(tempfile.mkdtemp(prefix='ki_sehen_einmal_'))
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.name = 'einmal_' + uuid.uuid4().hex[:8]
        (self.ordner / self.name).mkdir()
        (self.ordner / self.name / '__init__.py').write_text(
            'import builtins\n'
            f'if getattr(builtins, "_{self.name}", False):\n'
            '    raise SystemError("zweites Laden")\n'
            f'builtins._{self.name} = True\n', encoding='utf-8')
        sys.path.insert(0, str(self.ordner))
        self.addCleanup(sys.path.remove, str(self.ordner))
        self.addCleanup(sys.modules.pop, self.name, None)

    def test_was_im_test_geladen_wird_bleibt_geladen(self):
        with module_ersetzen({'irgendwas_' + self.name: None}):
            __import__(self.name)
        self.assertIn(self.name, sys.modules)
        __import__(self.name)            # kein zweites Laden, also kein SystemError

    def test_ersatz_wird_genau_zurueckgesetzt(self):
        echtes = __import__(self.name)
        with module_ersetzen({self.name: 'ersatz', 'neu_' + self.name: 'auch'}):
            self.assertEqual(sys.modules[self.name], 'ersatz')
            self.assertEqual(sys.modules['neu_' + self.name], 'auch')
        self.assertIs(sys.modules[self.name], echtes)
        self.assertNotIn('neu_' + self.name, sys.modules)

    def test_fehlt_entfernt_voruebergehend(self):
        echtes = __import__(self.name)
        with module_ersetzen({self.name: FEHLT}):
            self.assertNotIn(self.name, sys.modules)
        self.assertIs(sys.modules[self.name], echtes)

    def test_auch_nach_einem_fehler_zurueckgesetzt(self):
        with self.assertRaises(RuntimeError):
            with module_ersetzen({'weg_' + self.name: 'x'}):
                raise RuntimeError('Test bricht ab')
        self.assertNotIn('weg_' + self.name, sys.modules)


if __name__ == '__main__':
    unittest.main()
