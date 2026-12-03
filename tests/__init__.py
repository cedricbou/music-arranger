"""Les tests ignorent l'audio.toml de la machine : un instrument déclaré, un port MIDI ou une latence
mesurée ici ne changent pas ce qu'ils attendent. Un test qui veut des réglages pointe `studio.CONFIG` ailleurs."""

import os

os.environ["ARR_AUDIO"] = os.devnull + ".absent"
