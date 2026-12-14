"""ChordPro : le morceau écrit pour un prompteur de scène, et son aperçu à l'écran."""

from __future__ import annotations

import re
import tomllib

import typer

from arr import audio, lyrics, structure, studio
from arr import chordpro as cho
from arr import sheet as sheets
from arr.app import LYRICS, LYRICS_TIMES, app
from arr.commands._common import count_in_bars, song_bars
from arr.commands._screen import song_chart
from arr.project import Project, ProjectError


def played_key(p: Project) -> tuple[str, int]:
    """La tonalité jouée et la transposition : celles de sheet.toml s'il existe, sinon l'original."""
    try:
        written = sheets.load(p.root)
    except tomllib.TOMLDecodeError as e:
        raise ProjectError(f"{sheets.SHEET_FILE} est mal écrit : {e} (arr sheet --edit, ou --reset)")
    if written is None:
        return sheets.key_name(str(p.song.get("key", ""))), 0
    seen = sheets.played(written)
    return seen["key"], seen["transpose"]


def neck_setting() -> tuple[list[str], int] | None:
    """L'instrument du rappel du manche : `[neck]` d'audio.toml, ou None s'il n'est pas déclaré."""
    wanted = studio.user_settings().get("neck")
    if wanted is None:
        return None
    strings = str(wanted.get("strings", "")).split() if isinstance(wanted, dict) else []
    frets = wanted.get("frets", 12) if strings else 0
    if not (all(re.fullmatch(sheets.NOTE, s) for s in strings) and type(frets) is int and 1 <= frets <= 24):
        how = 'strings = "E A D G" (de la plus grave à la plus aiguë) et frets = 12 (de 1 à 24)'
        raise ProjectError(f"[neck] de {studio.CONFIG} est mal écrit : écris {how}")
    return strings, frets


def song_lyrics(p: Project, passages: list[structure.Passage]) -> tuple[dict, list[str], str]:
    """Les paroles de chaque section avec leur instant chanté, ce qui en est laissé de côté, et d'où elles viennent."""
    from arr.engines.transcription import first_sung

    f, times = p.root / LYRICS, p.root / LYRICS_TIMES
    if not f.exists():
        return {}, [], "sans paroles"
    synced = times.read_text() if times.exists() else None
    parts = lyrics.placed(f.read_text(), synced, p.sections, first_sung(p.root / "score"))
    if parts is None:
        why = f"{len(lyrics.blocks(f.read_text()))} balises pour {len(p.sections)} sections, paroles laissées de côté"
        return {}, [f"{LYRICS} : {why} — relis {LYRICS}"], "sans paroles"
    by = {s.name: part for s, part in zip(p.sections, parts, strict=True)}
    kept = {passage.section for passage in passages}
    warnings = [
        f"{name} : plus courte qu'une mesure, ses paroles sont laissées de côté — relis {LYRICS}"
        for name, lines in by.items()
        if lines and name not in kept
    ]
    source = f"paroles de {LYRICS}" + (f", placées par {LYRICS_TIMES}" if synced else ", réparties")
    return by, warnings, source


def song_passages(p: Project) -> list[structure.Passage]:
    """Les passages du morceau sur ses mesures, ou l'erreur qui dit ce qu'il manque pour les avoir."""
    chart = song_chart(p)
    if not chart:
        raise ProjectError("pas d'accords : lance arr transcribe")
    if all(bar[2] == 1 for bar in chart):
        raise ProjectError("pas de grille de mesures : lance arr analyze")
    passages = structure.default(p.sections, chart)
    if not passages:
        raise ProjectError("aucune section ne couvre une mesure : vois arr sections list, puis arr sections set")
    return passages


def written(p: Project, passages: list[structure.Passage], key: str, shift: int) -> list[structure.Passage]:
    """Les passages tels que le fichier les écrit : sans la levée, la dernière mesure complétée, après le décompte."""
    out = cho.edges(passages, key, shift)
    if not (lead := count_in_bars(p)) or not out:
        return out
    read = song_bars(p)
    # Le temps des clics d'`arr play` ; sans analyse, celui de la première mesure.
    start, end, beats, _ = out[0].bars[0]
    beat = audio.period(read[0]) if read and len(read[0]) > 1 else (end - start) / beats
    return cho.count_in(out, lead, beat)


def written_bars(p: Project) -> list[tuple[float, float, int]]:
    """Les mesures telles que le fichier ChordPro les écrit : (début, fin, temps), la levée retirée.

    La première est la mesure 1 du prompteur ; c'est sur elles que l'horloge MIDI se règle.
    """
    key, shift = played_key(p)
    passages = song_passages(p)
    cut = passages[-1].bars[-1][2]  # la dernière mesure, coupée par la fin de l'enregistrement
    bars = [bar[:3] for passage in written(p, passages, key, shift) for bar in passage.bars]
    if bars and bars[-1][2] != cut:  # complétée sur le papier : son tempo reste celui joué
        start, end, beats = bars[-1]
        bars[-1] = (start, start + (end - start) * beats / cut, beats)
    return bars


def prepare(p: Project) -> tuple[dict, list[cho.Block], int, list[str], str]:
    """Tout ce qu'il faut pour écrire le fichier : en-tête, passages en grilles, mesure, alertes, sources."""
    passages = song_passages(p)
    key, shift = played_key(p)
    words, warnings, source = song_lyrics(p, passages)
    passages = written(p, passages, key, shift)
    blocks = cho.layout(passages, words, key, shift)
    warnings += [
        f"{b.name} : aucun accord — relis la transcription" for b in blocks if not b.chords and b.name != cho.COUNT_IN
    ]
    head = {
        "project": p.root.name,
        "title": p.song.get("title", p.root.name),
        "artist": p.song.get("artist", ""),
        "key": key,
        "tempo": round(float(p.song.get("bpm", 0))),
        "duration": cho.duration(passages),
    }
    sources = f"structure de l'original · accords de la transcription · {source}"
    if lead := count_in_bars(p):
        sources = f"décompte de {lead} mesure{'s' if lead > 1 else ''} · {sources}"
    if (neck := neck_setting()) and (lines := cho.neck(key, *neck)):
        head["neck"] = lines
        sources += f" · rappel du manche {' '.join(neck[0])}, {neck[1]} cases"
    return head, blocks, cho.meter(passages), warnings, sources


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'s' if n > 1 else ''}"


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def chords_of(block: cho.Block) -> list:
    return [(g.beats, [bars for bars, _ in g.lines]) for g in block.grids]


def report(head: dict, blocks: list[cho.Block], usual: int, warnings: list[str], sources: str, path: str) -> None:
    from rich.console import Console
    from rich.table import Table

    console = Console(highlight=False)
    total = sum(b.bars for b in blocks)
    facts = f"{head['key']} · ♩{head['tempo']} · {usual}/4 · {total} mesures · {head['duration']}"
    console.print(f"[bold]{head['title']}[/] → {path}   [dim]{facts}[/]")
    console.print(f"  [dim]{sources}[/]\n")
    table = Table.grid(padding=(0, 3))
    seen: dict[str, list] = {}
    for b in blocks:
        if seen.get(b.name) == chords_of(b):
            detail = "comme le premier"
        else:
            seen.setdefault(b.name, chords_of(b))
            lines = sum(len(g.lines) for g in b.grids)
            detail = plural(lines, "ligne") + " de mesures"
            if b.odd:
                at = ", ".join(f"{beats} temps à {clock(start)}" for start, beats in b.odd)
                detail += f", dont {'une mesure' if len(b.odd) == 1 else f'{len(b.odd)} mesures'} de {at}"
            if b.sung:
                detail += f" · {plural(b.sung, 'ligne')} de paroles en repère"
        table.add_row(f"  {b.name}", f"{b.bars:>3} mes.", detail, "1 rappel" if b.cue else "")
    console.print(table)
    if warnings:
        console.print()
    for warning in warnings:
        console.print(f"  [yellow]⚠ {warning}[/]")
    console.print("  [dim]arr chordpro --show : le lire ici, passage par passage[/]")


def show(head: dict, blocks: list[cho.Block], usual: int) -> None:
    from rich.console import Console
    from rich.markup import escape

    console = Console(highlight=False)
    console.print(
        f"[bold]{escape(head['title'])}[/] · {head['key']} · ♩{head['tempo']} · {usual}/4 · {head['duration']}"
    )
    for line in head.get("neck", []):
        console.print(f"  [yellow]{escape(line)}[/]")
    width = max(len(bar) for b in blocks for g in b.grids for bars, _ in g.lines for bar in bars) + 2

    def cell(bar: str) -> str:
        marks = " ".join("[dim].[/]" if c == "." else f"[bold cyan]{escape(c)}[/]" for c in bar.split())
        return " " + marks + " " * (width - len(bar)) + "[dim]|[/]"

    for b in blocks:
        cue = f"     [yellow]{escape(b.cue)}[/]" if b.cue else ""
        console.print(f"\n  [bold]{escape(b.name.upper()):<12}[/]{b.bars:>3} mes.{cue}")
        current = usual
        for g in b.grids:
            for i, (bars, words) in enumerate(g.lines):
                lead = f"{g.beats}/4 " if i == 0 and g.beats != current else "    "
                tail = f"  {escape(words)}" if words else ""
                console.print(f"{lead}[dim]|[/]" + "".join(cell(bar) for bar in bars) + tail)
            current = g.beats


@app.command()
def chordpro(
    display: bool = typer.Option(False, "--show", help="Montre le morceau ici, passage par passage, sans l'écrire."),
) -> None:
    """Écrit le morceau en fichier ChordPro pour un prompteur de scène : export/<dossier>.cho.

    Une grille d'accords standard par passage, dans l'ordre joué : quatre mesures par ligne,
    une case par temps, les paroles chantées sur ces mesures en repère après la dernière
    barre. Le fichier est dans la tonalité jouée (`transpose` de sheet.toml) et se réécrit
    en entier à chaque appel : c'est le projet qu'on corrige, jamais le fichier.

    Avec un instrument déclaré dans `[neck]` d'audio.toml, le fichier commence par un rappel
    du manche : les notes de la gamme de cette tonalité, corde par corde.
    """
    p = Project.find()
    head, blocks, usual, warnings, sources = prepare(p)
    if display:
        show(head, blocks, usual)
        return
    out = p.root / "export" / f"{p.root.name}.cho"
    out.parent.mkdir(exist_ok=True)
    out.write_text(cho.write(head, blocks, usual))
    report(head, blocks, usual, warnings, sources, str(out.relative_to(p.root)))
