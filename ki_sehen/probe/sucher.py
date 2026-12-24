#!/usr/bin/env python3
"""Der echte Knoten semantic_perception, nur das Modell ist ersetzt.

Für die Probe mit ``kamera.py`` auf einem Rechner ohne Grafikkarte: Die rote
Fläche im Bild gilt als Tasse. llmdet base braucht dort bis zu einer Minute je
Bild. Start mit denselben Angaben wie der echte Sucher (README, „Probe ohne
Roboter“).
"""
import numpy as np
import semantic_perception.semantic_perception_node as knoten


class RoteFlaeche:
    geraet = 'Probe ohne Modell'

    def __init__(self, *_):
        pass

    def laden(self):
        pass

    def erkenne(self, bgr):
        b, g, r = (bgr[:, :, i].astype(int) for i in range(3))
        vs, us = np.where((r > 130) & (g < 90) & (b < 90))
        if len(vs) <= 20:
            return []
        return [('mug', 0.71, (float(us.min()), float(vs.min()), us.max() + 1.0, vs.max() + 1.0))]


if __name__ == '__main__':
    knoten.GroundingErkenner = RoteFlaeche
    knoten.main()
