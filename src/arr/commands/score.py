"""Partition, paroles, sections et analyse du morceau."""

from __future__ import annotations

from typing import Optional

import typer

from arr import audio
from arr.app import LYRICS, LYRICS_TIMES, ORIGINAL, SCORE, app, lyrics_app, sections_app
from arr.commands._common import (
    COUNT_IN,
    count_in_bars,
    numbered_bars,
    read_grid,
    reference,
    review_line,
    save_analysis,
)
from arr.project import Project, ProjectError, Section

# `[song] sections` dans song.toml : les sections viennent d'`arr sections set`, pas de la transcription.
BY_HAND = "set"


@app.command()
def analyze() -> None:
    """Détecte temps, mesures, tempo et tonalité.

    Garde aussi ce que le détecteur entendait entre les temps : un temps manqué dans un passage
    sans batterie est alors compté partout où la grille se lit (écran, prompteur, horloge, décompte).
    La dernière ligne dit combien de passages restent à relire (`arr review`).
    """
    from arr.engines import analysis

    p = Project.find()
    ref = reference(p)
    beats, downbeats = analysis.beats(ref)
    heard = analysis.activations(ref)
    save_analysis(p, beats, downbeats, heard)
    beats, downbeats = read_grid(beats, downbeats, heard)
    p.song["bpm"] = analysis.tempo(beats)
    p.song["key"] = analysis.key(ref)
    p.song["duration"] = round(audio.duration(ref), 3)
    p.save()
    typer.echo(f"bpm {p.song['bpm']}  tonalité {p.song['key']}  {len(downbeats)} mesures")
    typer.echo(review_line(p))


@app.command()
def transcribe(
    sections: bool = typer.Option(
        False, "--sections", help="Reprend les sections détectées, même si tu as posé les tiennes."
    ),
) -> None:
    """Transcrit l'original en partition : mélodie, accords, tempo, tonalité, sections.

    Les sections posées à la main (`arr sections set`) sont gardées telles quelles ; seule une
    transcription avec --sections les remplace par celles qu'elle détecte.

    La dernière ligne dit combien de passages restent à relire (`arr review`).
    """
    from arr import grid, measure
    from arr.engines import analysis, transcription

    p = Project.find()
    original = p.root / ORIGINAL
    if not original.exists():
        raise ProjectError("pas de morceau original (arr import <fichier>)")
    # La grille d'arr analyze vient d'abord : si SheetSage2 refuse la partition, elle est
    # réécrite sur ces barres-là (fiche 008).
    # analysis.json garde ce que beat_this a détecté ; le reste se fait sur la grille remise d'aplomb.
    detected, heard = analysis.beats(original), analysis.activations(original)
    beats, downbeats = read_grid(*detected, heard)
    typer.echo("transcription en cours (quelques minutes pour un morceau entier)...")
    out = p.root / "score"
    done = transcription.transcribe(original, out, beats, grid.regular_bars(downbeats, beats))
    if "repaired" in done:
        typer.secho(
            f"SheetSage2 a refusé la partition ({done['repaired']}) : réécrite sur les mesures d'arr analyze",
            fg="yellow",
        )
    if "missing" in done:
        typer.secho(
            f"SheetSage2 n'a pas pu écrire la partition : {done['missing']}. Accords, tempo et sections sont là ;"
            " seul arr render en a besoin (relance arr transcribe pour réessayer)",
            fg="yellow",
        )
    info = transcription.read(out)
    # Le tempo de la partition fixe celui des prises : on le mesure sur l'audio, au BPM près,
    # car SheetSage2 peut se tromper d'une unité et les prises dériveraient.
    bpm = round(60 / measure.period(beats))
    transcription.set_tempo(out, bpm)
    save_analysis(p, *detected, heard)
    p.song.update(bpm=bpm, key=info["key"], duration=round(audio.duration(original), 3))
    kept = bool(p.sections) and p.song.get("sections") == BY_HAND and not sections
    if not kept:
        p.song.pop("sections", None)
        p.set_sections([Section(*s) for s in measure.snap_sections(info["sections"], numbered_bars(p))])
    p.save()
    written = f"  -> {SCORE}" if "missing" not in done else ""
    typer.echo(f"bpm {bpm}  tonalité {info['key']}  {len(downbeats)} mesures{written}")
    sections_list()
    if kept:
        typer.secho(
            "sections gardées : tu les as posées à la main ; arr transcribe --sections reprend celles détectées",
            fg="yellow",
        )
    typer.echo(review_line(p))


@lyrics_app.command("fetch")
def lyrics_fetch(
    artist: Optional[str] = typer.Argument(None, help="Par défaut, l'artiste du projet."),
    title: Optional[str] = typer.Argument(None, help="Par défaut, le titre du projet."),
    force: bool = typer.Option(False, "--force", help="Remplace un lyrics.txt existant."),
    times: bool = typer.Option(
        False, "--times", help="N'écrit que lyrics.lrc, les instants de chaque ligne : lyrics.txt reste tel quel."
    ),
) -> None:
    """Télécharge les paroles depuis LRCLIB et les range par section dans lyrics.txt.

    Les paroles horodatées sont gardées telles quelles dans lyrics.lrc : elles disent sur
    quelle mesure chaque ligne est chantée (`arr lyrics show`).
    """
    from arr import lyrics
    from arr.engines.transcription import first_sung

    p = Project.find()
    target, stamps = p.root / LYRICS, p.root / LYRICS_TIMES
    if target.exists() and not force and not times:
        raise ProjectError(f"{LYRICS} existe déjà (--force pour le remplacer, --times pour n'ajouter que les instants)")
    artist, title = artist or p.song.get("artist"), title or p.song.get("title")
    if not artist or not title:
        raise ProjectError("donne l'artiste et le titre : arr lyrics fetch ARTISTE TITRE")
    found = lyrics.fetch(artist, title)
    synced = found.get("syncedLyrics")
    if synced:
        stamps.write_text(synced.strip() + "\n")
    if times:
        if not synced:
            raise ProjectError(
                f"LRCLIB n'a pas d'horodatage pour {artist} - {title} : les lignes resteront sans mesure"
            )
        typer.echo(f"{LYRICS_TIMES} : {len(lyrics.timed(synced))} lignes horodatées ; {LYRICS} inchangé")
    elif synced and p.sections:
        target.write_text(lyrics.tagged(synced, p.sections, first_sung(p.root / "score")))
        typer.echo(f"{LYRICS} : paroles rangées dans {len(p.sections)} sections ; relis et corrige le découpage")
    else:
        target.write_text(found["plainLyrics"].strip() + "\n")
        why = "pas de sections (arr transcribe d'abord)" if not p.sections else "paroles non horodatées"
        typer.secho(
            f"{LYRICS} : paroles brutes, {why} ; ajoute les balises [Verse], [Chorus]... à la main", fg="yellow"
        )


@lyrics_app.command("show")
def lyrics_show() -> None:
    """Montre les paroles section par section, chaque ligne avec la mesure où elle commence."""
    from arr import lyrics
    from arr.engines.transcription import first_sung

    p = Project.find()
    target, stamps = p.root / LYRICS, p.root / LYRICS_TIMES
    if not target.exists():
        raise ProjectError(f"pas de {LYRICS} : lance arr lyrics fetch")
    synced = stamps.read_text() if stamps.exists() else None
    parts = lyrics.placed(target.read_text(), synced, p.sections, first_sung(p.root / "score"))
    if parts is None:
        found = len(lyrics.blocks(target.read_text()))
        raise ProjectError(
            f"{LYRICS} a {found} balises pour {len(p.sections)} sections : une balise par section, dans l'ordre"
        )
    bars, lead = numbered_bars(p), count_in_bars(p)
    untimed = 0
    for s, part in zip(p.sections, parts, strict=True):
        typer.secho(s.name, bold=True)
        for text, t in part:
            if t is None:
                untimed += 1
            where = "   —   " if t is None else f"mes. {lead + max(1, sum(b <= t for b in bars)):<3}"
            typer.echo(f"  {where} {text}")
    total = sum(len(part) for part in parts)
    if not synced:
        typer.secho(f"{total} lignes sans instant : arr lyrics fetch --times pour les placer", fg="yellow")
    elif untimed:
        typer.secho(
            f"{untimed} ligne(s) sur {total} sans instant (ajoutées à la main, ou absentes de {LYRICS_TIMES})",
            fg="yellow",
        )


@sections_app.command("set")
def sections_set(
    spec: str = typer.Argument(..., help='Ex. "intro:1-8 couplet:9-24 refrain:25-40".'),
    count_in: Optional[int] = typer.Option(
        None,
        "--count-in",
        help="Mesures de décompte du groupe avant le morceau : les numéros les comptent (intro:3-6 après 2). 0 le retire.",
    ),
) -> None:
    """Définit les sections en numéros de mesure (inclusifs, à partir de 1).

    Les numéros sont ceux de la grille d'accords et du prompteur. Avec un décompte, gardé dans
    song.toml, la mesure 1 est son premier temps : les numéros d'un batteur qui compte son
    décompte se tapent tels quels. La section qui commence sur la première mesure du morceau
    prend aussi ce qui la précède (la levée).
    """
    p = Project.find()
    if count_in is not None:
        if count_in < 0:
            raise ProjectError("--count-in : un nombre de mesures, 0 pour aucun décompte")
        if count_in:
            p.song[COUNT_IN] = count_in
        else:
            p.song.pop(COUNT_IN, None)
    lead, bars = count_in_bars(p), numbered_bars(p)
    ends = bars[1:] + [max(float(p.song.get("duration") or 0.0), bars[-1])]
    first_bar, last_bar = lead + 1, lead + len(bars)
    out = []
    for item in spec.split():
        name, _, span = item.partition(":")
        first, _, last = span.partition("-")
        if not name or not first.isdigit() or not (last or first).isdigit():
            raise ProjectError(f"{item} : écris nom:début-fin en numéros de mesure, par exemple refrain:25-32")
        first, last = int(first), int(last or first)
        if not first_bar <= first <= last <= last_bar:
            counted = f" ; 1 à {lead} : le décompte" if lead else ""
            raise ProjectError(f"{item} : les mesures du morceau vont de {first_bar} à {last_bar}{counted}")
        start = 0.0 if first == first_bar else bars[first - first_bar]
        out.append(Section(name, round(start, 3), round(ends[last - first_bar], 3)))
    p.set_sections(out)
    p.song["sections"] = BY_HAND  # arr transcribe les garde
    p.save()
    sections_list()


@sections_app.command("snap")
def sections_snap() -> None:
    """Pose les bornes des sections sur les barres de mesure, pour des boucles qui retombent juste.

    `arr transcribe` le fait déjà ; cette commande sert aux projets transcrits avant, ou après
    un nouvel `arr analyze`.
    """
    from arr import measure

    p = Project.find()
    before = [(s.name, s.start, s.end) for s in p.sections]
    if not before:
        raise ProjectError("pas de sections (arr transcribe ou arr sections set)")
    after = measure.snap_sections(before, numbered_bars(p))
    p.set_sections([Section(*s) for s in after])
    p.save()
    sections_list()
    kept = {s[0] for s in after}
    moved = max((abs(a[1] - b[1]) for a in after for b in before if a[0] == b[0]), default=0.0)
    typer.echo(f"bornes déplacées de {moved * 1000:.0f} ms au plus")
    if gone := [s[0] for s in before if s[0] not in kept]:
        typer.secho(f"plus courtes qu'une mesure, retirées : {', '.join(gone)}", fg="yellow", err=True)


@sections_app.command("list")
def sections_list() -> None:
    """Affiche les sections : leurs mesures, comptées comme sur la grille et le prompteur, et leurs instants."""
    p = Project.find()
    try:
        bars, lead = numbered_bars(p), count_in_bars(p)
    except ProjectError:
        bars, lead = [], 0
    ends = bars[1:] + [max(float(p.song.get("duration") or 0.0), bars[-1])] if bars else []
    if lead:
        typer.echo(f"{'décompte':<12} {'mes. 1-' + str(lead):<12}")
    for s in p.sections:
        # Les mesures d'une section sont celles dont le milieu tombe dedans, comme sur la grille.
        inside = [
            lead + i + 1 for i, (a, b) in enumerate(zip(bars, ends, strict=True)) if s.start <= (a + b) / 2 < s.end
        ]
        where = (f"mes. {inside[0]}-{inside[-1]}" if len(inside) > 1 else f"mes. {inside[0]}") if inside else ""
        typer.echo(f"{s.name:<12} {where:<12} {s.start:7.2f} s -> {s.end:7.2f} s")
