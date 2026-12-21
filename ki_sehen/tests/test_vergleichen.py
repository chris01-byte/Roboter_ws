"""Vergleich von Anfang bis Ende, ohne echtes Modell: Läufe, Ablage, Urteil, Bericht."""
import contextlib
import io
import json
import unittest
from unittest import mock

from hilfe import GROSSER_PLAN, ORDNER, MitOrdner, grafikkarte_nachgestellt

import vergleichen as v
from sehen.bildsatz import lesen, speichern
from sehen.modelle import Attrappe, ModellFehler
from sehen.treffer import Grenzen, Treffer


def aufruf(*argumente):
    """main() aufrufen; gibt (Rückgabewert, Ausgabe, Fehlerausgabe) zurück."""
    aus, fehler = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(aus), contextlib.redirect_stderr(fehler):
        try:
            code = v.main([str(a) for a in argumente])
        except SystemExit as ende:
            code = ende.code
    return code, aus.getvalue(), fehler.getvalue()


class VonAnfangBisEnde(MitOrdner):
    def test_vollkommener_sucher_erfuellt_belegt(self):
        satz = self.satz(GROSSER_PLAN)
        code, aus, _ = aufruf(satz.ordner, '--sucher', 'attrappe', '--leise',
                              '--ergebnis', self.ordner / 'ergebnis.json')
        self.assertEqual(code, 0)
        self.assertIn('120 geprüfte Bilder (60 mit Tasse, 60 ohne; nah 30, fern 30)', aus)
        self.assertIn('B1 gefunden, nah (bis 2,0 m)     ja    30/30 (100 %)', aus)
        self.assertIn('B1 gefunden, fern                ja    30/30 (100 %)', aus)
        self.assertIn('B2 nichts erfunden               ja    0 von 60', aus)
        self.assertNotIn('nicht belegt', aus)
        self.assertIn('Ein Sucher allein erfüllt die Kriterien: attrappe:1:0', aus)
        self.assertIn('nach Entfernung: 1 m 15/15 · 2 m 15/15 · 2,5 m 15/15 · 3,5 m 15/15', aus)
        ergebnis = json.loads((self.ordner / 'ergebnis.json').read_text('utf-8'))
        k = ergebnis['einzeln'][0]['kriterien']
        self.assertEqual((k['B1_nah'], k['B1_fern'], k['B2'], k['B2_belegt'], k['erfuellt']),
                         (True, True, True, True, True))
        self.assertEqual(ergebnis['bildsatz']['woerter'][:2], ['cup', 'mug'])
        self.assertTrue((satz.ordner / 'laeufe' / 'lauf_attrappe_1_0.json').exists())

    def test_kleiner_bildsatz_ist_nur_vorlaeufig(self):
        satz = self.satz()                               # 12 Bilder, 4 ohne Gegenstand
        code, aus, _ = aufruf(satz.ordner, '--sucher', 'attrappe', '--leise')
        self.assertEqual(code, 1, 'ohne 50 Bilder ohne Gegenstand ist nichts belegt')
        self.assertIn('nicht belegt: nötig sind 50 solche Bilder', aus)
        self.assertIn('Vorläufig gut, aber noch nicht belegt: attrappe:1:0', aus)
        self.assertIn('Achtung: nur 4 Bilder ohne Gegenstand', aus)

    def test_schwacher_sucher_faellt_durch(self):
        satz = self.satz(GROSSER_PLAN)
        code, aus, _ = aufruf(satz.ordner, '--sucher', 'attrappe:0.6:0.3', '--leise')
        self.assertEqual(code, 1)
        self.assertRegex(aus, r'B1 gefunden, nah \(bis 2,0 m\)     NEIN')
        self.assertIn('Kein Modell erfüllt alle Kriterien', aus)
        self.assertIn('zum Vergleich bei Schwelle 0,35 (Einstellung im Knoten heute)', aus)

    def test_paar_rettet_einen_sucher_der_erfindet(self):
        satz = self.satz(GROSSER_PLAN)
        code, aus, _ = aufruf(satz.ordner, '--sucher', 'attrappe:1:0.3', '--pruefer', 'attrappe', '--leise')
        self.assertEqual(code, 0)
        self.assertIn('== Paar attrappe:1:0.3 + attrappe:1:0', aus)
        self.assertIn('Bestes Paar: attrappe:1:0.3 + attrappe:1:0', aus)
        self.assertIn('== Prüfer (allein als Erkenner) attrappe:1:0', aus)
        self.assertRegex(aus, r'der Prüfer wird auf \d+ von 120 Bildern gefragt')
        self.assertIn('B5 Speicher                      offen nicht gemessen', aus)

    def test_ungepruefte_bilder_zaehlen_nicht(self):
        satz = self.satz(GROSSER_PLAN)
        for bild in satz.bilder[:5]:
            bild.geprueft = False
        speichern(satz)
        code, aus, _ = aufruf(satz.ordner, '--sucher', 'attrappe', '--leise')
        self.assertIn('115 geprüfte Bilder', aus)
        self.assertIn('5 Bilder sind noch nicht beschriftet', aus)

    def test_beispiel_aus_dem_repository_laeuft(self):
        code, aus, _ = aufruf(ORDNER / 'beispiel', '--sucher', 'attrappe', '--leise',
                              '--ablage', self.ordner / 'ablage')
        self.assertEqual(code, 1)
        self.assertIn('12 geprüfte Bilder (8 mit Tasse, 4 ohne; nah 5, fern 3)', aus)
        self.assertFalse((ORDNER / 'beispiel' / 'laeufe').exists())


class Eingaben(MitOrdner):
    def test_fehlende_angaben(self):
        satz = self.satz()
        self.assertEqual(aufruf(satz.ordner)[0], 2)
        self.assertEqual(aufruf(self.ordner / 'nichts', '--sucher', 'attrappe')[0], 2)
        self.assertEqual(aufruf(satz.ordner, '--sucher', 'attrappe', '--iou', '2')[0], 2)
        code, _, fehler = aufruf(satz.ordner, '--sucher', 'unbekannt')
        self.assertIn('unbekannt', str(code) + fehler)

    def test_noch_nichts_beschriftet(self):
        satz = self.satz()
        for bild in satz.bilder:
            bild.geprueft = False
        speichern(satz)
        code, _, fehler = aufruf(satz.ordner, '--sucher', 'attrappe')
        self.assertEqual(code, 2)
        self.assertIn('beschriften.py', fehler)

    def test_ergebnisse_nicht_ins_repository(self):
        satz = self.satz()
        for schalter in ('--ablage', '--ergebnis'):
            code, _, fehler = aufruf(satz.ordner, '--sucher', 'attrappe', schalter, ORDNER / 'x.json')
            self.assertEqual(code, 2)
            self.assertIn('Repository', fehler)
        self.assertFalse((ORDNER / 'x.json').exists())

    def test_modellfehler_wird_klartext(self):
        satz = self.satz()
        with mock.patch.object(Attrappe, 'vorbereiten', side_effect=ModellFehler('Gewichte fehlen')):
            code, _, fehler = aufruf(satz.ordner, '--sucher', 'attrappe', '--leise')
        self.assertEqual(code, 2)
        self.assertIn('Gewichte fehlen', fehler)


class Ablage(MitOrdner):
    def test_zweiter_lauf_rechnet_nicht_neu(self):
        satz = self.satz()
        aufruf(satz.ordner, '--sucher', 'attrappe', '--leise')
        with mock.patch.object(Attrappe, 'erkenne', side_effect=AssertionError('nicht nötig')) as erkenne:
            code, aus, _ = aufruf(satz.ordner, '--sucher', 'attrappe', '--leise')
            self.assertEqual(erkenne.call_count, 0)
        self.assertIn('7/7', aus)

    def test_neu_rechnet_alles_noch_einmal(self):
        satz = self.satz()
        aufruf(satz.ordner, '--sucher', 'attrappe', '--leise')
        with mock.patch.object(Attrappe, 'erkenne', return_value=[]) as erkenne:
            aufruf(satz.ordner, '--sucher', 'attrappe', '--leise', '--neu')
            self.assertEqual(erkenne.call_count, 12)

    def test_neue_bilder_werden_nachgerechnet(self):
        satz = self.satz()
        for bild in satz.bilder[:3]:
            bild.geprueft = False
        speichern(satz)
        aufruf(satz.ordner, '--sucher', 'attrappe', '--leise')
        for bild in satz.bilder:
            bild.geprueft = True
        speichern(satz)
        echtes = Attrappe.erkenne
        with mock.patch.object(Attrappe, 'erkenne', autospec=True, side_effect=echtes) as erkenne:
            code, aus, _ = aufruf(satz.ordner, '--sucher', 'attrappe', '--leise')
            self.assertEqual(erkenne.call_count, 3)
        self.assertIn('12 geprüfte Bilder', aus)

    def test_andere_wortliste_macht_die_ablage_ungueltig(self):
        satz = self.satz()
        aufruf(satz.ordner, '--sucher', 'attrappe', '--leise')
        daten = json.loads((satz.ordner / 'bildsatz.json').read_text('utf-8'))
        daten['klassen'][0]['woerter'] = ['cup', 'coffee cup']
        (satz.ordner / 'bildsatz.json').write_text(json.dumps(daten), encoding='utf-8')
        with mock.patch.object(Attrappe, 'erkenne', return_value=[]) as erkenne:
            aufruf(satz.ordner, '--sucher', 'attrappe', '--leise')
            self.assertEqual(erkenne.call_count, 12)

    def test_nur_auswerten(self):
        satz = self.satz()
        code, _, fehler = aufruf(satz.ordner, '--sucher', 'attrappe', '--nur-auswerten')
        self.assertEqual(code, 2)
        self.assertIn('kein gespeicherter Lauf', fehler)
        aufruf(satz.ordner, '--sucher', 'attrappe', '--leise')
        with mock.patch.object(Attrappe, 'vorbereiten', side_effect=AssertionError('kein Modell starten')):
            code, aus, _ = aufruf(satz.ordner, '--sucher', 'attrappe', '--nur-auswerten')
        self.assertIn('7/7', aus)

    def test_kaputte_ablage_wird_neu_gerechnet(self):
        satz = self.satz()
        (satz.ordner / 'laeufe').mkdir()
        (satz.ordner / 'laeufe' / 'lauf_attrappe_1_0.json').write_text('{kaputt', encoding='utf-8')
        code, aus, _ = aufruf(satz.ordner, '--sucher', 'attrappe', '--leise')
        self.assertIn('7/7', aus)


class LaufTest(MitOrdner):
    def test_ein_bild_darf_scheitern(self):
        satz = self.satz()
        modell = Attrappe(satz)
        echtes = modell.erkenne

        def manchmal(bild):
            if bild.name == 'b_0005.png':
                raise ValueError('Bild kaputt')
            return echtes(bild)

        modell.erkenne = manchmal
        lauf = v.lauf_ausfuehren(modell, satz)
        self.assertEqual(list(lauf.fehler), ['b_0005.png'])
        self.assertEqual(len(lauf.treffer), 11)
        self.assertIsNone(lauf.speicher_mib)

    def test_scheitern_die_ersten_bilder_liegt_es_am_modell(self):
        satz = self.satz()
        modell = Attrappe(satz)
        modell.erkenne = mock.Mock(side_effect=RuntimeError('CUDA out of memory'))
        geschlossen = []
        modell.schliessen = lambda: geschlossen.append(True)
        with self.assertRaisesRegex(ModellFehler, 'CUDA out of memory'):
            v.lauf_ausfuehren(modell, satz)
        self.assertEqual(modell.erkenne.call_count, 3)
        self.assertEqual(geschlossen, [True], 'das Modell wird auch nach einem Fehler geschlossen')

    def test_treffer_werden_klassen_und_auf_das_bild_beschnitten(self):
        satz = self.satz()
        modell = Attrappe(satz)
        modell.erkenne = lambda bild: [('mug', 0.7, (-5.0, -5.0, 400.0, 100.0)), ('unbekannt', 0.9, (1, 1, 5, 5))]
        lauf = v.lauf_ausfuehren(modell, satz)
        self.assertEqual(lauf.treffer['b_0001.png'], [Treffer('Tasse', 0.7, (0.0, 0.0, 320.0, 100.0))])

    def test_rundlauf_der_ablage(self):
        satz = self.satz()
        lauf = v.lauf_ausfuehren(Attrappe(satz), satz)
        lauf.speicher_mib, lauf.grafikkarte = 1234.5, 'RTX 3090'
        wieder = v.lauf_aus_daten(json.loads(json.dumps(lauf.als_daten())))
        self.assertEqual(wieder.speicher_mib, 1234.5)
        self.assertEqual(sorted(wieder.treffer), sorted(lauf.treffer))
        erster = lauf.treffer['b_0001.png'][0]
        self.assertAlmostEqual(wieder.treffer['b_0001.png'][0].wert, erster.wert, places=3)


class Speicher(MitOrdner):
    def _paar(self, sucher_mib, pruefer_mib):
        satz = self.satz(GROSSER_PLAN)
        sucher = v.lauf_ausfuehren(Attrappe(satz), satz)
        pruefer = v.lauf_ausfuehren(Attrappe(satz, kern=2), satz)
        sucher.speicher_mib, pruefer.speicher_mib = sucher_mib, pruefer_mib
        return v.paar_auswerten(sucher, pruefer, satz, Grenzen())

    def test_b5_rechnet_den_planer_mit(self):
        paar = self._paar(1536.0, 4096.0)
        self.assertEqual(paar['speicher_mit_planer_gb'], 13.1)
        self.assertTrue(paar['kriterien']['B5'])
        self.assertTrue(paar['kriterien']['erfuellt'])
        self.assertIn('B5 Speicher bis 20 GB            ja    13,10 GB mit Planer (7,6 GB)',
                      '\n'.join(v.bericht_paar(paar, Grenzen(), 120)))

    def test_b5_zu_viel(self):
        paar = self._paar(2048.0, 12288.0)
        self.assertFalse(paar['kriterien']['B5'])
        self.assertFalse(paar['kriterien']['erfuellt'])

    def test_zeitgrenze(self):
        satz = self.satz(GROSSER_PLAN)
        lauf = v.lauf_ausfuehren(Attrappe(satz), satz)
        for datei in lauf.sekunden:
            lauf.sekunden[datei] = 0.8
        als_sucher = v.einzeln_auswerten(lauf, satz, Grenzen(), 'sucher', None)
        als_pruefer = v.einzeln_auswerten(lauf, satz, Grenzen(), 'pruefer', None)
        self.assertFalse(als_sucher['kriterien']['B4'])
        self.assertFalse(als_sucher['kriterien']['erfuellt'])
        self.assertTrue(als_pruefer['kriterien']['B4'])



class MitGrafikkarte(MitOrdner):
    """Wie auf dem KI-Rechner mit RTX 3090 (Befund vom 20.12.2026: dort zeigte
    die Attrappe 0 MiB Grafikspeicher, und B5 galt als gemessen)."""

    def test_attrappe_hat_keinen_grafikspeicher(self):
        satz = self.satz()
        aufrufe = []
        with grafikkarte_nachgestellt(3072.0, aufrufe):
            lauf = v.lauf_ausfuehren(Attrappe(satz), satz)
        self.assertIsNone(lauf.speicher_mib)
        self.assertIsNone(lauf.grafikkarte)
        self.assertEqual(aufrufe, [], 'die Attrappe fasst die Grafikkarte nicht an')

    def test_modell_auf_der_grafikkarte_wird_gemessen(self):
        satz = self.satz()
        modell = Attrappe(satz)
        modell.nutzt_grafikkarte = True
        aufrufe = []
        with grafikkarte_nachgestellt(3072.0, aufrufe):
            lauf = v.lauf_ausfuehren(modell, satz)
        self.assertEqual((lauf.speicher_mib, lauf.grafikkarte), (3072.0, 'RTX 3090 (nachgestellt)'))
        self.assertEqual(aufrufe[:2], ['leeren', 'zurücksetzen'])
        self.assertIn('warten', aufrufe)

    def test_bericht_mit_attrappen_bleibt_ehrlich(self):
        satz = self.satz(GROSSER_PLAN)
        with grafikkarte_nachgestellt(0.0):
            code, aus, _ = aufruf(satz.ordner, '--sucher', 'attrappe:1:0.3', '--pruefer', 'attrappe', '--leise')
        self.assertEqual(code, 0)
        self.assertIn('B5 Speicher                      offen nicht gemessen', aus)
        self.assertNotIn('GB mit Planer', aus)



class Nachpruefen(MitOrdner):
    """Befund vom 21.12.2026: Wenige Fotos ohne eingezeichnete Tasse, in denen
    alle Modelle sehr sicher eine Tasse sehen, trieben die Schwellen auf 0,9
    und mehr. Das Werkzeug nennt solche Fotos zum Nachprüfen."""

    def setUp(self):
        super().setUp()
        self.satz_ = self.satz(GROSSER_PLAN)
        ohne = [b for b in self.satz_.bilder if not b.objekte]
        self.verdacht, self.zweites, self.leise = ohne[0], ohne[1], ohne[2]
        self.rahmen = (100.0, 60.0, 130.0, 100.0)
        from sehen.bildsatz import Objekt
        self.verdacht.objekte = [Objekt('Schüssel', self.rahmen)]
        mit = next(b for b in self.satz_.bilder if b.objekte and b.objekte[0].klasse == 'Tasse')

        def lauf(name, treffer):
            return v.Lauf(modell={'angabe': name}, woerter=self.satz_.woerter(), treffer=treffer)

        self.laeufe = {
            'a': lauf('a', {self.verdacht.datei: [Treffer('Tasse', 0.96, self.rahmen)],
                            self.zweites.datei: [Treffer('Tasse', 0.5, (0, 0, 20, 20))],
                            self.leise.datei: [Treffer('Tasse', 0.2, (0, 0, 20, 20))],
                            mit.datei: [Treffer('Tasse', 0.99, mit.objekte[0].rahmen)]}),
            'b': lauf('b', {self.verdacht.datei: [Treffer('Tasse', 0.91, self.rahmen),
                                                 Treffer('Tasse', 0.4, (0, 0, 20, 20))],
                            self.zweites.datei: [Treffer('Schüssel', 0.99, (0, 0, 20, 20))]}),
        }

    def test_reihenfolge_und_inhalt(self):
        eintraege = v.nachzupruefen(self.satz_, self.laeufe, Grenzen(), 10)
        self.assertEqual([e['datei'] for e in eintraege], [self.verdacht.datei, self.zweites.datei])
        erster = eintraege[0]
        self.assertEqual((erster['modelle'], erster['hoechster'], erster['auf_rahmen']), (2, 0.96, ['Schüssel']))
        self.assertEqual(erster['werte'], {'a': 0.96, 'b': 0.91})
        self.assertEqual((eintraege[1]['modelle'], eintraege[1]['auf_rahmen']), (1, []),
                         'eine erkannte Schüssel zählt nicht, nur Tassen')
        self.assertEqual(len(v.nachzupruefen(self.satz_, self.laeufe, Grenzen(), 1)), 1)

    def test_bericht(self):
        zeilen = v.bericht_nachpruefen(v.nachzupruefen(self.satz_, self.laeufe, Grenzen(), 10), 2)
        text = '\n'.join(zeilen)
        self.assertIn(f'{self.verdacht.datei}: 2 von 2 Modellen, höchster Wert 0,96, liegt auf dem Rahmen „Schüssel“',
                      text)
        self.assertIn(f'{self.zweites.datei}: 1 von 2 Modellen, höchster Wert 0,50', text)
        self.assertIn('--nur-auswerten', text)
        self.assertIn('keine', '\n'.join(v.bericht_nachpruefen([], 2)))

    def test_ueber_die_kommandozeile(self):
        satz = self.satz(GROSSER_PLAN, name='cli')
        code, aus, _ = aufruf(satz.ordner, '--sucher', 'attrappe:1:0.3', '--leise', '--nachpruefen', '3')
        self.assertIn('== Zum Nachprüfen', aus)
        self.assertEqual(aus.count('von 1 Modellen, höchster Wert'), 3)
        code, aus, _ = aufruf(satz.ordner, '--sucher', 'attrappe:1:0.3', '--leise', '--nur-auswerten')
        self.assertNotIn('Zum Nachprüfen', aus, 'nur auf Wunsch')



class GlasRegeln(MitOrdner):
    """Befund vom 21.12.2026: Die Modelle nennen Wassergläser „cup“. Streng
    gezählt treibt das die Schwellen hoch; die Regeln --grau und
    --eine-klasse-je-ort machen beide Lesarten messbar, ohne Modelllauf."""

    def setUp(self):
        super().setUp()
        from sehen.bildsatz import Objekt, speichern
        self.satz_ = self.satz(GROSSER_PLAN)
        ohne = [b for b in self.satz_.bilder if not b.objekte]
        glas = (200.0, 80.0, 230.0, 120.0)
        for bild in ohne[:3]:
            bild.objekte = [Objekt('Glas', glas)]
        speichern(self.satz_)
        treffer = {}
        for bild in self.satz_.bilder:
            if bild.objekte and bild.objekte[0].klasse == 'Tasse':
                treffer[bild.datei] = [Treffer('Tasse', 0.6, bild.objekte[0].rahmen)]
        # Zwei Gläser hält das Modell eher für Glas, eines eher für eine Tasse.
        treffer[ohne[0].datei] = [Treffer('Tasse', 0.95, glas), Treffer('Glas', 0.97, glas)]
        treffer[ohne[1].datei] = [Treffer('Tasse', 0.93, glas), Treffer('Glas', 0.96, glas)]
        treffer[ohne[2].datei] = [Treffer('Tasse', 0.94, glas), Treffer('Glas', 0.40, glas)]
        lauf = v.Lauf(modell={'art': 'attrappe', 'name': '1/0', 'angabe': 'attrappe:1:0'},
                      woerter=self.satz_.woerter(), treffer=treffer,
                      sekunden={b.datei: 0.01 for b in self.satz_.bilder})
        ablage = self.satz_.ordner / 'laeufe'
        ablage.mkdir()
        v.ablage_datei(ablage, 'attrappe:1:0').write_text(json.dumps(lauf.als_daten()), encoding='utf-8')

    def lauf(self, *regeln):
        return aufruf(self.satz_.ordner, '--sucher', 'attrappe', '--nur-auswerten', *regeln)

    def test_streng_zaehlt_jedes_glas_als_fehler(self):
        code, aus, _ = self.lauf()
        self.assertEqual(code, 1)
        self.assertIn('Regeln: streng', aus)
        self.assertIn('B1 gefunden, nah (bis 2,0 m)     NEIN  0/30', aus)

    def test_glas_als_grauklasse(self):
        code, aus, _ = self.lauf('--grau', 'Glas')
        self.assertEqual(code, 0)
        self.assertIn('Regeln: Tassen-Treffer auf „Glas“ zählen weder als Fund noch als Fehler', aus)
        self.assertIn('B1 gefunden, nah (bis 2,0 m)     ja    30/30', aus)
        self.assertIn('B2 nichts erfunden               ja    0 von 60', aus)

    def test_eine_klasse_je_ort(self):
        code, aus, _ = self.lauf('--eine-klasse-je-ort')
        self.assertEqual(code, 0)
        self.assertIn('je Ort zählt nur der stärkste Treffer', aus)
        self.assertIn('B2 nichts erfunden               ja    1 von 60', aus, 'ein Glas bleibt „Tasse“')

    def test_falsche_grauklasse(self):
        for name, meldung in (('Hund', 'keine Klasse'), ('Tasse', 'Zielklasse')):
            code, _, fehler = self.lauf('--grau', name)
            self.assertEqual(code, 2)
            self.assertIn(meldung, fehler)


class PrueferAllein(MitOrdner):
    """Befund vom 21.12.2026: llmdet:base erfüllte als Prüfer allein alles,
    das Ergebnis nannte ihn aber nicht, weil es nur Sucher und Paare ansah."""

    def test_schneller_pruefer_wird_genannt(self):
        satz = self.satz(GROSSER_PLAN)
        lauf = v.lauf_ausfuehren(Attrappe(satz), satz)
        for datei in lauf.sekunden:
            lauf.sekunden[datei] = 0.19
        pruefer = v.einzeln_auswerten(lauf, satz, Grenzen(), 'pruefer', None)
        schwacher = v.lauf_ausfuehren(Attrappe(satz, 0.5, 0.0), satz)
        sucher = v.einzeln_auswerten(schwacher, satz, Grenzen(), 'sucher', None)
        zahlen = v.bildsatz_zahlen(satz, Grenzen())
        text = '\n'.join(v.empfehlung([sucher, pruefer], [], zahlen, Grenzen()))
        self.assertIn('Ein Prüfer erfüllt allein alle Kriterien, auch die Zeitgrenze des Suchers (0,5 s): '
                      'attrappe:1:0', text)
        self.assertNotIn('Kein Modell erfüllt', text)
        self.assertTrue(v.brauchbar({'einzeln': [sucher, pruefer], 'paare': [], 'grenzen': Grenzen().__dict__}))

    def test_langsamer_pruefer_nicht(self):
        satz = self.satz(GROSSER_PLAN)
        lauf = v.lauf_ausfuehren(Attrappe(satz), satz)
        for datei in lauf.sekunden:
            lauf.sekunden[datei] = 0.8
        pruefer = v.einzeln_auswerten(lauf, satz, Grenzen(), 'pruefer', None)
        self.assertEqual(v.pruefer_als_sucher([pruefer], Grenzen().b4_sucher_s), [])


if __name__ == '__main__':
    unittest.main()
