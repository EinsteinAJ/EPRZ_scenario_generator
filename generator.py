"""Generate a Sweatbox scenario with a chosen number and spacing of arrivals."""

import argparse
import re
from pathlib import Path


AIRPORT = "EPRZ"
DEFAULT_TEMPLATE = (
    Path(__file__).resolve().parent
    / "ATC"
    / "szkolenia"
    / "Sweatbox"
    / "S2"
    / AIRPORT
    / "EPRZ_TWR_3_27.txt"
)


def split_scenario(text: str) -> tuple[list[str], list[list[str]]]:
    lines = text.splitlines()
    flight_starts = [
        index - 1
        for index, line in enumerate(lines)
        if line.startswith("@N:")
        and index > 0
        and lines[index - 1] == "PSEUDOPILOT:ALL"
    ]
    if not flight_starts:
        raise ValueError("Szablon nie zawiera bloków lotów w formacie @N.")

    header = lines[: flight_starts[0]]
    blocks = [
        lines[start : flight_starts[index + 1] if index + 1 < len(flight_starts) else len(lines)]
        for index, start in enumerate(flight_starts)
    ]
    return header, blocks


def flight_plan_destination(block: list[str]) -> str | None:
    for line in block:
        if line.startswith("$FP"):
            fields = line.split(":")
            return fields[9] if len(fields) > 9 else None
    return None


def block_callsign(block: list[str]) -> str:
    for line in block:
        if line.startswith("@N:"):
            fields = line.split(":")
            if len(fields) > 1:
                return fields[1]
    raise ValueError("Blok lotu nie zawiera poprawnej linii @N.")


def block_squawk(block: list[str]) -> str | None:
    for line in block:
        if line.startswith("@N:"):
            fields = line.split(":")
            return fields[2] if len(fields) > 2 else None
    return None


def identifiers(blocks: list[list[str]], field: int) -> set[str]:
    result = set()
    for block in blocks:
        for line in block:
            if line.startswith("@N:"):
                fields = line.split(":")
                if len(fields) > field:
                    result.add(fields[field])
                break
    return result


def replace_identifier(block: list[str], old: str, new: str) -> list[str]:
    pattern = re.compile(rf"(?<![A-Z0-9]){re.escape(old)}(?![A-Z0-9])")
    result = []
    for line in block:
        if line.startswith(f"$FP{old}:"):
            result.append(f"$FP{new}:{line[len(old) + 4:]}")
        else:
            result.append(pattern.sub(new, line))
    return result


def set_block_start(block: list[str], start_minute: int) -> list[str]:
    result = list(block)
    start_line = f"START:{start_minute}"
    for index, line in enumerate(result):
        if line.startswith("START:"):
            result[index] = start_line
            return result

    for index, line in enumerate(result):
        if line.startswith("$ROUTE:"):
            result.insert(index + 1, start_line)
            return result

    result.append(start_line)
    return result


def next_squawk(used: set[str]) -> str:
    for number in range(1000, 7778):
        code = str(number)
        if all(digit in "01234567" for digit in code) and code not in used:
            used.add(code)
            return code
    raise ValueError("Brak wolnych kodów transpondera dla kolejnych przylotów.")


def make_arrival(
    source: list[str],
    occurrence: int,
    start_minute: int,
    used_callsigns: set[str],
    used_squawks: set[str],
) -> list[str]:
    result = list(source)
    source_callsign = block_callsign(source)
    source_squawk = block_squawk(source)

    if occurrence:
        serial = occurrence
        while True:
            callsign = f"ARR{serial:03d}"
            if callsign not in used_callsigns:
                break
            serial += 1
        result = replace_identifier(result, source_callsign, callsign)
        used_callsigns.add(callsign)

        squawk = next_squawk(used_squawks)
        for index, line in enumerate(result):
            if line.startswith("@N:"):
                fields = line.split(":")
                fields[2] = squawk
                result[index] = ":".join(fields)
                break
    else:
        used_callsigns.add(source_callsign)
        if source_squawk is not None:
            used_squawks.add(source_squawk)

    return set_block_start(result, start_minute)


def generate_scenario(text: str, arrival_count: int, interval: int) -> str:
    if arrival_count < 0:
        raise ValueError("Liczba przylotów nie może być ujemna.")
    if interval < 1:
        raise ValueError("Odstęp między przylotami musi wynosić co najmniej 1 minutę.")

    header, blocks = split_scenario(text)
    arrivals = [block for block in blocks if flight_plan_destination(block) == AIRPORT]
    departures = [block for block in blocks if flight_plan_destination(block) != AIRPORT]
    if arrival_count and not arrivals:
        raise ValueError(f"Szablon nie zawiera przylotów do {AIRPORT}.")

    used_callsigns = identifiers(blocks, 1)
    used_squawks = identifiers(blocks, 2)
    generated_arrivals = []
    profile_occurrences = [0] * len(arrivals)
    for index in range(arrival_count):
        profile_index = index % len(arrivals)
        occurrence = profile_occurrences[profile_index]
        profile_occurrences[profile_index] += 1
        generated_arrivals.append(
            make_arrival(
                arrivals[profile_index],
                occurrence,
                index * interval,
                used_callsigns,
                used_squawks,
            )
        )

    output_blocks = []
    inserted_arrivals = False
    for block in blocks:
        if flight_plan_destination(block) == AIRPORT:
            if not inserted_arrivals:
                output_blocks.extend(generated_arrivals)
                inserted_arrivals = True
        else:
            output_blocks.append(block)
    if not inserted_arrivals:
        output_blocks.extend(generated_arrivals)

    output_lines = header[:]
    for block in output_blocks:
        output_lines.extend(block)
    return "\n".join(output_lines).rstrip() + "\n"


def prompt_integer(label: str, default: int, minimum: int) -> int:
    while True:
        value = input(f"{label} [{default}]: ").strip()
        if not value:
            return default
        try:
            number = int(value)
        except ValueError:
            print("Podaj liczbę całkowitą.")
            continue
        if number < minimum:
            print(f"Wartość musi wynosić co najmniej {minimum}.")
            continue
        return number


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, help="Ścieżka do pliku scenariusza")
    parser.add_argument("--arrivals", type=int, help="Liczba przylotów")
    parser.add_argument("--interval", type=int, help="Odstęp między przylotami w minutach")
    parser.add_argument("--output", type=Path, help="Ścieżka pliku wynikowego")
    args = parser.parse_args()

    template = args.template or DEFAULT_TEMPLATE
    if not template.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku szablonu: {template}")
    arrival_count = args.arrivals
    if arrival_count is None:
        arrival_count = prompt_integer("Liczba przylotów", 6, 0)
    interval = args.interval
    if interval is None:
        interval = prompt_integer("Odstęp między przylotami (minuty)", 5, 1)

    output = args.output or template.with_name(f"{template.stem}_generated{template.suffix}")
    if output.exists():
        raise FileExistsError(f"Plik już istnieje, wybierz inną ścieżkę: {output}")

    scenario = generate_scenario(template.read_text(encoding="utf-8"), arrival_count, interval)
    output.write_text(scenario, encoding="utf-8")
    print(f"Zapisano scenariusz: {output}")
    print(f"Przyloty: {arrival_count}, odstęp: {interval} min")


if __name__ == "__main__":
    main()