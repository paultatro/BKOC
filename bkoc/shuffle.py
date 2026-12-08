"""Seeded shuffles over the verified character table.

Only stat bytes 4-7 and the nickname field are written; ID/flag bytes 0-3 are never touched.
"""
import random
from .tables import Rom, GAO_QIU, LAST_SLOT, STAT_LIMITS

# Slot 1 (Tattooed Priest) is the only character with stat byte 7 = 0, which may be a marker.
PINNED = {1}
SHUFFLABLE = [i for i in range(GAO_QIU + 1, LAST_SLOT) if i not in PINNED]

# Never replaced by a new general: named story figures, plus every hero whose nickname matches
# one of the 108 Stars of the novel. The ROM has no reliable Star marker (byte 1 is NOT one:
# Little Li Guang, God of War and others have its high bit set), so this list is matched by
# hand from the nicknames and may be incomplete. That is why new generals are off by default.
LIKELY_STARS = {
    "Little Li Guang", "God of War", "Beautiful Beard", "Double Clubs", "Red Maned Demon",
    "Like Ren Gui", "Rival Ren Gui", "Winged Tiger", "Mountain Tiger", "Sick Guan Suo",
    "Golden Eyed Cub", "Flea on a Drum", "Yellow Hair Dog", "Nine Tailed", "Iron Fan",
    "Single Blossom", "Blue Eye Tiger", "Laughing Tiger", "Iron Armed", "Tigress", "Gardener",
    "Lesser Wei Chi", "Faceless", "Cloud Guardian", "Spot Neck Tiger", "Arrow Tiger",
    "Spotted Snake", "Tiger Fighter", "Iron Whistle", "Iron Faced", "Magic Scribe", "Jade Armor",
    "Purple Bearded", "God of Accounts", "Magic Physician", "Heaven Thunder", "Mighty Ape",
    "Hued Leopard", "Death Defier", "Eagle in Clouds", "Jade Banner", "Tyrant King",
    "Magic Flautist", "Eight Armed Lo", "Heaven Flyer", "Demon Lord", "Little Judge",
    "She-devil", "Jade Amazon", "Unstoppable",
    # Possible Stars (Daylight Rat Bai Sheng, Fair-faced Zheng Tianshou, Brocade Tiger
    # Yan Shun, Road God Yu Baosi): protected to be safe.
    "Carefree Rat", "Handsome Rogue", "Gold Eye Tiger", "Tall as a Tree",
}
KEEP_IDENTITY = {"Golden Lotus"} | LIKELY_STARS

NEW_GENERAL_NAMES = [
    "Salt Smuggler", "Iron Lantern", "River Ghost", "Bronze Gong", "Night Owl",
    "Ferry Wolf", "Ash Phoenix", "Rope Dancer", "Hill Hermit", "Thirsty Blade",
    "Red Abacus", "Jade Gambler", "Paper Tiger", "Lantern Thief", "Copper Hound",
    "Mist Walker", "Toll Breaker", "Ink Assassin", "Silk Bandit", "Grey Heron",
]

GAO_QIU_POWER = {"classic": 76, "stronger": 95, "weaker": 55}


def power(stats):
    return sum(stats)


def shuffle_stats(rom: Rom, rng: random.Random, tier_size: int = 16, chaos: bool = False):
    """Swap whole stat blocks between characters of similar overall power (or all, with chaos)."""
    ranked = sorted(SHUFFLABLE, key=lambda i: (-power(rom.stats(i)), i))
    groups = [ranked] if chaos else [ranked[k:k + tier_size] for k in range(0, len(ranked), tier_size)]
    for group in groups:
        blocks = [rom.stats(i) for i in group]
        rng.shuffle(blocks)
        for i, b in zip(group, blocks):
            rom.set_stats(i, b)


def nudge_stats(rom: Rom, rng: random.Random, spread: int = 6):
    """Keep every character's own stats, shifting up to `spread` points between bytes 4-6.

    The shift is zero-sum, so each hero's stat total stays the same. Familiar heroes keep their
    strengths and weaknesses, and the strongest-first pecking order doesn't move. Byte 7
    (range 0-50) moves by at most 1 and never drops to 0.
    """
    if not 1 <= spread <= 20:
        raise ValueError("--gentle spread must be 1-20")
    for i in SHUFFLABLE:
        s = list(rom.stats(i))
        for _ in range(50):
            d0, d1 = rng.randint(-spread, spread), rng.randint(-spread, spread)
            d = (d0, d1, -(d0 + d1))
            new = [v + dv for v, dv in zip(s[:3], d)]
            if abs(d[2]) <= spread and all(0 <= v <= hi for v, hi in zip(new, STAT_LIMITS)):
                s[:3] = new
                break
        s[3] = min(STAT_LIMITS[3], max(1, s[3] + rng.randint(-1, 1)))
        rom.set_stats(i, tuple(s))


def new_general_slots(rom: Rom, n: int):
    """The n weakest slots that aren't protected story figures or likely Stars.

    Byte 1's high bit is kept as an extra filter (it leaves out the core cast), but it does
    not mark the 108 Stars; KEEP_IDENTITY does the protecting.
    """
    eligible = [i for i in SHUFFLABLE
                if rom.id_bytes(i)[1] & 0x80
                and rom.name(i) not in KEEP_IDENTITY
                and rom.count_text(rom.name(i)) == 1]
    eligible.sort(key=lambda i: (power(rom.stats(i)), i))
    return eligible[:n]


def add_new_generals(rom: Rom, rng: random.Random, n: int):
    if n <= 0:
        return []
    taken = set(rom.names())
    names = [x for x in NEW_GENERAL_NAMES if x not in taken]
    if n > len(names):
        raise ValueError(f"At most {len(names)} new generals are available")
    slots = new_general_slots(rom, n)
    if len(slots) < n:
        raise ValueError(f"Only {len(slots)} slots can safely host new generals")
    # Mid-table characters (ranks 30-150) are worth recruiting but not game-breaking.
    ranked = sorted(SHUFFLABLE, key=lambda i: -power(rom.stats(i)))[30:150]
    pool = [rom.stats(i) for i in ranked]
    added = []
    for slot, name in zip(slots, rng.sample(names, n)):
        old = rom.name(slot)
        rom.set_name(slot, name)
        rom.set_stats(slot, tuple(rng.choice(pool)[k] for k in range(4)))
        added.append((slot, old, name))
    return added


def set_gao_qiu(rom: Rom, preset: str):
    s = rom.stats(GAO_QIU)
    rom.set_stats(GAO_QIU, (GAO_QIU_POWER[preset],) + s[1:])
