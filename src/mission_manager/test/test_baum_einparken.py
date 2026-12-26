"""Bäume der Raumfahrt mit Einparken (KONZEPT 10.32).

Der heutige Teilbaum (und der mit Freikommen) steht Element für Element
unverändert als Etappe in einer Wiederholung, bis auf die Wahl des Reglers für
angelernte Durchfahrten (KONZEPT 10.37, ohne Nachricht FollowPath wie vorher). Eine
Etappe beginnt nur, solange Amadeus nicht am Ziel ist, und Erfolg gibt es nur am
echten Ziel. Die Ausgangsbäume bleiben unverändert (eigene Tests)."""
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

from test_baum_freikommen import gleich, _oben

_BAEUME = Path(__file__).resolve().parent.parent / 'behavior_trees'
PAARE = {
    'navigate_to_pose_raumfahrt_einparken.xml': 'navigate_to_pose_raumfahrt.xml',
    'navigate_to_pose_raumfahrt_freikommen_einparken.xml':
        'navigate_to_pose_raumfahrt_freikommen.xml',
}


def _ohne_reglerwahl(test, teil):
    """Nimmt die Wahl des Reglers (KONZEPT 10.37) aus dem Teilbaum und prüft sie: genau
    ein ControllerSelector direkt vor FollowPath, Vorgabe FollowPath (ohne Nachricht
    fährt derselbe Regler wie im Ausgangsbaum)."""
    eltern = {kind: e for e in teil.iter() for kind in e}
    wahl = [k for k in teil.iter() if k.tag == 'ControllerSelector']
    test.assertEqual(len(wahl), 1)
    test.assertEqual(wahl[0].attrib, {'selected_controller': '{regler}',
                                      'default_controller': 'FollowPath',
                                      'topic_name': 'controller_selector'})
    geschwister = list(eltern[wahl[0]])
    folgt = geschwister[geschwister.index(wahl[0]) + 1]
    test.assertEqual((folgt.tag, folgt.get('controller_id')), ('FollowPath', '{regler}'))
    eltern[wahl[0]].remove(wahl[0])
    folgt.set('controller_id', 'FollowPath')


def _ziel_erreicht(knoten, name):
    return (knoten.tag == 'GoalReached' and knoten.get('goal') == '{goal}'
            and knoten.get('name') == name and len(knoten) == 0)


class BaumEinparken(unittest.TestCase):

    def test_etappen_um_den_unveraenderten_teilbaum(self):
        for datei, quelle in PAARE.items():
            with self.subTest(datei=datei):
                _w, oben = _oben(_BAEUME / datei)
                _q, quelle_oben = _oben(_BAEUME / quelle)
                self.assertEqual(oben.tag, 'Sequence')
                self.assertEqual(oben.attrib, quelle_oben.attrib)
                leeren, immer, schluss = list(oben)
                quelle_leeren, quelle_teil = list(quelle_oben)
                self.assertEqual(gleich(leeren, quelle_leeren), [])
                # ForceSuccess(Repeat(Sequence(Inverter(GoalReached), Teilbaum)))
                self.assertEqual((immer.tag, immer.attrib), ('ForceSuccess', {}))
                (wiederholen,) = list(immer)
                self.assertEqual(wiederholen.tag, 'Repeat')
                self.assertEqual(int(wiederholen.get('num_cycles')), 12)
                (etappe,) = list(wiederholen)
                self.assertEqual((etappe.tag, etappe.get('name')), ('Sequence', 'Etappe'))
                nicht, teil = list(etappe)
                self.assertEqual(nicht.tag, 'Inverter')
                self.assertTrue(_ziel_erreicht(list(nicht)[0], 'SchonAmZiel'))
                self.assertEqual(len(nicht), 1)
                # bis auf die Wahl des Reglers (10.37) Element für Element gleich
                _ohne_reglerwahl(self, teil)
                self.assertEqual(gleich(teil, quelle_teil), [])
                # Erfolg nur am echten Ziel
                self.assertTrue(_ziel_erreicht(schluss, 'AmEchtenZiel'))

    def test_keine_zusaetzliche_bewegung_im_baum(self):
        """Nur die Knoten, die der Ausgangsbaum schon hat, dazu Wiederholung und
        Zielprüfung; kein Spin, DriveOnHeading oder neues BackUp."""
        neu_erlaubt = {'ForceSuccess', 'Repeat', 'Sequence', 'Inverter', 'GoalReached',
                       'ControllerSelector'}
        for datei, quelle in PAARE.items():
            with self.subTest(datei=datei):
                tags = {k.tag for k in ET.parse(_BAEUME / datei).iter()}
                quelle_tags = {k.tag for k in ET.parse(_BAEUME / quelle).iter()}
                self.assertEqual(tags - quelle_tags, neu_erlaubt - quelle_tags)
                zaehle = [k.tag for k in ET.parse(_BAEUME / datei).iter()]
                quelle_zaehle = [k.tag for k in ET.parse(_BAEUME / quelle).iter()]
                for bewegung in ('FollowPath', 'BackUp', 'Spin', 'DriveOnHeading'):
                    self.assertEqual(zaehle.count(bewegung), quelle_zaehle.count(bewegung))


if __name__ == '__main__':
    unittest.main()
