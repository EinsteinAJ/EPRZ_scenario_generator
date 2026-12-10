import argparse
import math
import random
import re
import sys
from pathlib import Path


AIRPORT = "EPRZ"
AIRPORT_POSITION = (50.1096044, 22.0458544)
# The current EPWW sector's EPRZ TMA OUT contour reaches about 43 NM from EPRZ.
FIRST_ARRIVAL_MIN_DISTANCE_NM = 47
FIRST_ARRIVAL_MAX_DISTANCE_NM = 52
NON_RNAV_MIN_DISTANCE_NM = 20
NON_RNAV_MAX_DISTANCE_NM = 40
NON_RNAV_QUEUE_CLEARANCE_DEGREES = 15
RNAV_MIN_ALTITUDE_FT = 15000
RNAV_MAX_ALTITUDE_FT = 36000
RNAV_ALTITUDE_STEP_FT = 1000
RNAV_DIST_MIN_NM = 5.0
RNAV_DIST_MAX_NM = 75.0
RNAV_QUEUE_ENTRY_POINTS = ("ARTOB", "ETITI", "LUXAR", "VELAX")
AIRCRAFT_FL_GSPD_KTS: dict[str, tuple[tuple[int, float], ...]] = {
    "E195": (
        (14000, 320.0),
        (16000, 334.0),
        (18000, 346.0),
        (20000, 357.0),
        (22000, 367.0),
        (24000, 379.0),
        (26000, 397.0),
        (28000, 432.0),
    ),
    "PA34": (
        (11000, 170.0),
        (12000, 170.0),
    ),
    "B738": (
        (14000, 330.0),
        (16000, 350.0),
        (18000, 361.0),
        (20000, 372.0),
        (22000, 380.0),
        (24000, 400.0),
        (26000, 432.0),
        (28000, 464.0),
    ),
    "CRJ9": (
        (14000, 341.0),
        (16000, 354.0),
        (18000, 365.0),
        (20000, 376.0),
        (22000, 417.0),
        (24000, 445.0),
        (26000, 452.0),
        (28000, 467.0),
    ),
}
EPRZ_TMA_OUTLINE = (
    (50.376944, 21.753611),
    (50.488889, 22.520556),
    (50.426389, 22.690833),
    (50.347500, 22.798611),
    (49.960442, 23.141408),
    (49.888333, 23.058333),
    (49.802541, 22.950439),
    (49.819444, 22.526667),
    (49.842222, 21.428889),
    (49.846944, 21.218889),
    (49.907778, 21.175833),
    (50.172500, 20.986389),
    (50.307222, 21.076667),
    (50.440833, 21.292500),
    (50.435000, 21.334167),
)
ARRIVAL_ROUTE_POINTS = {
    "ARTOB": (49.844167, 21.348056),
    "ETITI": (50.395833, 21.219722),
    "LUXAR": (49.930000, 21.175278),
    "NIDIP": (50.290556, 21.612778),
    "RSW": (50.108611, 22.134028),
    "VELAX": (50.488889, 22.520556),
}
AIRPORT_LONGITUDES = {
    "EPRZ": 22.019,
    "EGSS": 0.235,
    "EDDB": 13.503,
    "EDDM": 11.786,
    "EPWA": 20.967,
    "RKSI": 126.451,
    "EPGD": 18.275,
    "HESH": 34.23,
    "LIBR": 17.95,
}
AIRCRAFT_CODE_CATEGORIES = {
    "B738": "C",
    "B739": "C",
    "CRJ9": "C",
    "E170": "C",
    "E195": "C",
    "AN12": "D",
    "B763": "D",
    "B744": "E",
    "B788": "E",
    "B773": "E",
    "B779": "F",
}
AIRLINE_AIRCRAFT_TYPES = {
    "LOT": frozenset({"B738", "B788", "E170", "E195"}),
    "RYR": frozenset({"B738"}),
    "WZZ": frozenset({"A20N", "A21N", "A320", "A321"}),
    "DLH": frozenset({"B744", "CRJ9"}),
    "SEU": frozenset({"B738"}),
    "BAW": frozenset({"B773", "B788"}),
    "CVK": frozenset({"AN12"}),
    "GTI": frozenset({"B744", "B763"}),
}
PARKING_STANDS = (
    ("APRON3-1", 50.1143194, 22.0278944, "D", 0),
    ("APRON3-2", 50.1143306, 22.0270639, "D", 0),
    ("APRON3-3", 50.1143444, 22.0262333, "D", 0),
    ("APRON3-4", 50.1142917, 22.0253083, "E", 0),
    ("APRON3-5", 50.1142306, 22.0243278, "E", 0),
    ("APRON3-7", 50.1120972, 22.0287194, "E", 2048),
    ("APRON3-15", 50.1143833, 22.0233333, "E", 0),
    ("APRON2-21", 50.1128472, 22.0080889, "C", 0),
    ("APRON2-22", 50.1128194, 22.0089028, "E", 0),
    ("APRON2-23", 50.1128083, 22.0099167, "E", 0),
    ("APRON2-24", 50.1126917, 22.0109972, "C", 0),
    ("APRON2-25", 50.1126833, 22.0115639, "C", 0),
)
B744_ALLOWED_STANDS = frozenset({"APRON3-4", "APRON3-7", "APRON3-15"})
STAND_BACK_OFFSET_METERS = 15
MAX_DEPARTURES = len(PARKING_STANDS)
MAX_LARGE_AIRCRAFT = 3
BUILTIN_TEMPLATE = """\
PSEUDOPILOT:ALL

AIRPORT_ALT:700.0

ILS27:50.1096044:22.0458544:50.1101873:22.0017266
ILS09:50.1101648:22.0017144:50.1095960:22.0458890
ILS:47.4483272:19.2214439:130.0
ILS:47.4450222:19.2583189:130.0

HOLDING:RZ372:114:-1
HOLDING:RZ751:179:-1
HOLDING:RZ731:74:1
HOLDING:RZ741:325:-1
HOLDING:RZ712:83:-1
HOLDING:RZ441:271:-1
HOLDING:RZ469:180:-1
HOLDING:RSW:264:1
HOLDING:ETITI:264:1
HOLDING:VELAX:264:1
HOLDING:LUMEQ:264:1
HOLDING:LUXAR:264:1
HOLDING:GOVRI:264:1
HOLDING:ARTOB:264:1

PSEUDOPILOT:ALL
CONTROLLER:EPRZ_X_TWR:126.805
PSEUDOPILOT:ALL
CONTROLLER:EPWW_ALL_CTR:125.450
PSEUDOPILOT:ALL
CONTROLLER:EPWW_S_CTR:123.625

PSEUDOPILOT:ALL
@N:RYR57CF:0000:1:50.1141702:22.0233220:700:0:0:0
$FPRYR57CF:*A:I:B738/M:420:EPRZ:0925::38000:EGSS:00:00:0:0::/V:GOVRI T738 DINOV DCT NAROX DCT TADUV DCT KUMER DCT NOGRO M40 RINIS
SIMDATA:RYR57CF:*:*:20:1:0.010
$ROUTE:RZ601 RZ623 GOVRI ORTEB XEVLU LUVOD ORSOX NUMBA OMFOL OLMUK DINOV NAROX TADUV KUMER NOGRO LUSOR RINIS
DELAY:1:2
REQALT::28000
INITIALPSEUDOPILOT:EPRZ_X_TWR

PSEUDOPILOT:ALL
@N:DLH2EK:0000:1:50.1141328:22.0243457:700:0:0:0
$FPDLH2EK:*A:I:CRJ9/M:420:EPRZ:1220::28000:EDDM:00:00:0:0::/V:GOVRI T738 XEVLU Z127 USALO/N0449F400 L984 PADKA DCT VOZ DCT BAVRI T110 BINGU T108 LANDU LANDU2B
SIMDATA:DLH2EK:*:*:20:1:0.010
$ROUTE:RZ601 RZ623 GOVRI ORTEB XEVLU USALO NOMIX LAVPI PADKA VOZ BAVRI BAMTA ROSAB BINGU TUSTO LANDU
DELAY:1:2
REQALT::28000
INITIALPSEUDOPILOT:EPRZ_X_TWR

PSEUDOPILOT:ALL
@N:CVK7060:0000:1:50.1121025:22.0286085:700:0:988:0
$FPCVK7060:*A:I:AN12/M:420:EPRZ:1200::28000:EDDB:00:00:0:0::/V:ETITI DCT KURON DCT BAREX DCT VAGON T205 NUKRO NUK24L
SIMDATA:CVK7060:*:*:20:1:0.010
$ROUTE:RZ601 RZ623 ETITI KURON BAREX VAGON SOVAM DIMEX LOLKO EVGAG GOVEN NUKRO
DELAY:1:2
REQALT::28000
INITIALPSEUDOPILOT:EPRZ_X_TWR

PSEUDOPILOT:ALL
@N:LOT3516:0000:1:50.1121025:22.0286085:700:0:988:0
$FPLOT3516:*A:I:B738/M:420:EPRZ:1200::24000:EPGD:00:00:0:0::/V:N0326F240 ETITI DCT RILAB DCT OSLOG/N0302F120
SIMDATA:LOT3516:*:*:20:1:0.010
$ROUTE:RZ601 RZ623 ETITI RILAB OSLOG
DELAY:1:2
REQALT::24000
INITIALPSEUDOPILOT:EPRZ_X_TWR

PSEUDOPILOT:ALL
@N:LOT3EN:0000:1:50.1141328:22.0253235:700:0:0:0
$FPLOT3EN:*A:I:E170/M:420:EPRZ:1100::25000:EPWA:00:00:0:0::/V:VELAX DCT LIMVI
SIMDATA:LOT3EN:*:*:20:1:0.010
$ROUTE:RZ601 RZ632 RZ633 VELAX LIMVI WA884 ENZAM LUWSO NIMIS REMDI AGESI TABET WA412 WA411 GOSIT WA409 WAS40 ILS11
DELAY:1:2
REQALT::28000
INITIALPSEUDOPILOT:EPRZ_X_TWR

PSEUDOPILOT:ALL
@N:LOT9001:4504:1:50.1125439:22.0088793:700:0:4068:0
$FPLOT9001:*A:I:E170/M:420:EPRZ:1100::25000:EPWA:00:00:0:0::/V:VELAX DCT LIMVI
SIMDATA:LOT9001:*:*:20:1:0.010
$ROUTE:RZ601 RZ632 RZ633 VELAX LIMVI
DELAY:1:2
REQALT::28000
INITIALPSEUDOPILOT:EPRZ_X_TWR

PSEUDOPILOT:ALL
@N:GTI9640:0000:1:50.1128229:22.0286543:1600:0:1092:0
$FPGTI9640:*A:I:B744/H:420:EPRZ:1555::37000:RKSI:00:00:0:0::/V:LUMEQ DCT PODAN DCT ROBTU DCT KENIN DCT KARIL DCT
SIMDATA:GTI9640:*:*:20:1:0.010
$ROUTE:RZ601 RZ642 RZ643 RZ644 LUMEQ PODAN ROBTU KENIN
DELAY:1:2
REQALT::28000
INITIALPSEUDOPILOT:EPRZ_X_TWR

PSEUDOPILOT:ALL
@N:SEU7551:0000:1:50.1128229:22.0286543:1600:0:1092:0
$FPSEU7551:*A:I:B738/M:420:EPRZ:1555::33000:HESH:00:00:0:0::/V:N0401F330 LUMEQ DCT PODAN DCT ROBTU DCT KENIN/N0425F370 DCT BADOR DCT LOMOS DCT NIKTI DCT MES DCT KUMBI L612 BLT Y851 SISIK V603 ALSOB
SIMDATA:SEU7551:*:*:20:1:0.010
$ROUTE:RZ601 RZ642 RZ643 RZ644 LUMEQ PODAN ROBTU KENIN BADOR LOMOS
DELAY:1:2
REQALT::33000
INITIALPSEUDOPILOT:EPRZ_X_TWR

PSEUDOPILOT:ALL
@N:RYR751:0000:1:50.1128229:22.0286543:1600:0:1092:0
$FPRYR751:*A:I:B738/M:420:EPRZ:1555::24000:LIBR:00:00:0:0::/V:LUXAR DCT LENOV R53 SLC A42 NIT L616 ALAMU DCT SIVLA DCT MADOS DCT BEVIS Z748 TROTA
SIMDATA:RYR751:*:*:20:1:0.010
$ROUTE:RZ601 RZ623 LUXAR LENOV
DELAY:1:2
REQALT::24000
INITIALPSEUDOPILOT:EPRZ_X_TWR

PSEUDOPILOT:ALL
@N:SEU7554:4501:1:48.9519448:21.2178331:16000:0:60:0
$FPSEU7554:*A:I:B738/M:420:HESH:::13000:EPRZ:00:00:0:0::/V:DCT SHM L677 CVO A16 RASDA M855 TOMBI UA16 AYT UQ26 TUDBU DCT UPAMA DCT BADOR DCT KENIN DCT ROBTU DCT ARTOB
SIMDATA:SEU7554:*:*:20:1:0.010
$ROUTE:ARTOB RZ729 RZ728 RZ731 RINLI RZ744 RZ778 RZW40 ILS27
DELAY:1:2
REQALT:ARTOB:13000
INITIALPSEUDOPILOT:EPRZ_X_TWR

PSEUDOPILOT:ALL
@N:LOT4YC:4502:1:51.1176128:21.9867958:16000:0:1724:0
$FPLOT4YC:*A:I:E195/M:420:EPWA:::13000:EPRZ:00:00:0:0::/V:XIMBA DCT VELAX
SIMDATA:LOT4YC:*:*:20:1:0.010
$ROUTE:VELAX RZ749 RZ751 LODVE RZ744 RZ778 RZW40 ILS27
DELAY:1:2
REQALT:VELAX:13000
INITIALPSEUDOPILOT:EPRZ_X_TWR

PSEUDOPILOT:ALL
@N:RYR482G:4503:1:49.8536806:20.0250742:16000:0:1040:0
$FPRYR482G:*A:I:B738/M:420:EGSS:::13000:EPRZ:00:00:0:0::/V:CLN P44 RATLO M197 REDFA L620 TACHA DCT KUMER DCT LASIS L986 LUXAR
SIMDATA:RYR482G:*:*:20:1:0.010
$ROUTE:LUXAR RZ729 RZ731 RINLI RZ744 RZ778 RZW40 ILS27
DELAY:1:2
REQALT:LUXAR:13000
INITIALPSEUDOPILOT:EPRZ_X_TWR

PSEUDOPILOT:ALL
@N:DLH6YN:4505:1:50.9671144:20.3182447:16000:0:1532:0
$FPDLH6YN:*A:I:CRJ9/M:420:EDDM:::13000:EPRZ:00:00:0:0::/V:ETITI
SIMDATA:DLH6YN:*:*:20:1:0.010
$ROUTE:ETITI NIDIP RZ711 RZ712 RZ706 GIFIV RZ744 RZ778 RZW40 ILS27
START:8
DELAY:1:2
REQALT:ETITI:13000
INITIALPSEUDOPILOT:EPRZ_X_TWR

PSEUDOPILOT:ALL
@N:SPKMS:4506:1:51.0793700:22.5943286:12000:0:2240:0
$FPSPKMS:*A:I:PA34/L:420:EPLB:::12000:EPRZ:00:00:0:0::/V:SWI DCT RSW
SIMDATA:SPKMS:*:*:20:1:0.010
$ROUTE:RSW
START:10
DELAY:1:2
REQALT:RSW:12000
INITIALPSEUDOPILOT:EPRZ_X_TWR

PSEUDOPILOT:ALL
@N:LOT2LK:4507:1:50.9429289:20.6579049:16000:0:1668:0
$FPLOT2LK:*A:I:E195/M:420:EPWA:::13000:EPRZ:00:00:0:0::/V:EVINA DCT ETITI
SIMDATA:LOT2LK:*:*:20:1:0.010
$ROUTE:ETITI NIDIP RZ711 RZ712 RZ706 GIFIV RZ744 RZ778 RZW40 ILS27
START:5
DELAY:1:2
REQALT:ETITI:13000
INITIALPSEUDOPILOT:EPRZ_X_TWR
"""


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


def departure_exit_point(block: list[str]) -> str:
    for line in block:
        if line.startswith("$ROUTE:"):
            route_points = line.partition(":")[2].split()
            for point in route_points:
                if not point.startswith("RZ"):
                    return point
            raise ValueError("Trasa odlotu nie zawiera punktu wyjścia z TMA.")
    raise ValueError("Blok odlotu nie zawiera trasy.")


def flight_plan_aircraft_type(block: list[str]) -> str | None:
    for line in block:
        if line.startswith("$FP"):
            fields = line.split(":")
            return fields[3] if len(fields) > 3 else None
    return None


def flight_plan_speed_knots(block: list[str]) -> int:
    for line in block:
        if line.startswith("$FP"):
            fields = line.split(":")
            if len(fields) <= 4:
                raise ValueError("Plan lotu nie zawiera prędkości samolotu.")
            try:
                speed = int(fields[4])
            except ValueError as error:
                raise ValueError(
                    f"Nieprawidłowa prędkość w planie lotu: {fields[4]}."
                ) from error
            if speed <= 0:
                raise ValueError("Prędkość samolotu w planie lotu musi być dodatnia.")
            return speed
    raise ValueError("Blok lotu nie zawiera planu lotu.")


def interpolate_speed_from_table(
    table: tuple[tuple[int, float], ...], altitude_ft: int
) -> float:
    if altitude_ft <= table[0][0]:
        return table[0][1]
    if altitude_ft >= table[-1][0]:
        return table[-1][1]

    for (low_alt, low_gs), (high_alt, high_gs) in zip(table, table[1:]):
        if low_alt <= altitude_ft <= high_alt:
            if high_alt == low_alt:
                return high_gs
            ratio = (altitude_ft - low_alt) / (high_alt - low_alt)
            return low_gs + ratio * (high_gs - low_gs)
    return table[-1][1]


def effective_arrival_speed_knots(block: list[str], altitude_ft: int) -> float:
    aircraft_type = flight_plan_aircraft_type(block)
    aircraft_code = aircraft_type.split("/", 1)[0] if aircraft_type else ""

    if aircraft_code in AIRCRAFT_FL_GSPD_KTS:
        return interpolate_speed_from_table(
            AIRCRAFT_FL_GSPD_KTS[aircraft_code], altitude_ft
        )
    if aircraft_code == "AN12":
        return 250.0
    return min(float(flight_plan_speed_knots(block)), 380.0)


def set_flight_plan_level(block: list[str], flight_level: int) -> list[str]:
    result = list(block)
    found_flight_plan = False
    found_aircraft_state = False
    for index, line in enumerate(result):
        if line.startswith("$FP"):
            fields = line.split(":")
            if len(fields) <= 8:
                raise ValueError("Plan lotu nie zawiera poziomu przelotowego.")
            fields[8] = str(flight_level)
            result[index] = ":".join(fields)
            found_flight_plan = True
        elif line.startswith("@N:"):
            fields = line.split(":")
            if len(fields) <= 6:
                raise ValueError("Pozycja samolotu nie zawiera aktualnej wysokości.")
            fields[6] = str(flight_level)
            result[index] = ":".join(fields)
            found_aircraft_state = True
        elif line.startswith("REQALT:"):
            fields = line.split(":")
            if len(fields) >= 3:
                fields[-1] = str(flight_level)
                result[index] = ":".join(fields)

    if not found_flight_plan:
        raise ValueError("Blok lotu nie zawiera planu lotu.")
    if not found_aircraft_state:
        raise ValueError("Blok lotu nie zawiera wysokości początkowej samolotu.")
    return result


def arrival_altitude_for_distance_nm(distance_to_entry_nm: float) -> int:
    if distance_to_entry_nm <= RNAV_DIST_MIN_NM:
        altitude = RNAV_MIN_ALTITUDE_FT
    elif distance_to_entry_nm >= RNAV_DIST_MAX_NM:
        altitude = RNAV_MAX_ALTITUDE_FT
    else:
        ratio = (distance_to_entry_nm - RNAV_DIST_MIN_NM) / (
            RNAV_DIST_MAX_NM - RNAV_DIST_MIN_NM
        )
        raw_altitude = RNAV_MIN_ALTITUDE_FT + ratio * (
            RNAV_MAX_ALTITUDE_FT - RNAV_MIN_ALTITUDE_FT
        )
        altitude = (
            round(raw_altitude / RNAV_ALTITUDE_STEP_FT) * RNAV_ALTITUDE_STEP_FT
        )
    return max(RNAV_MIN_ALTITUDE_FT, min(RNAV_MAX_ALTITUDE_FT, int(altitude)))


def set_rnav_arrival_level(block: list[str], flight_level_ft: int) -> list[str]:
    result = list(block)
    found_aircraft_state = False
    for index, line in enumerate(result):
        if line.startswith("@N:"):
            fields = line.split(":")
            if len(fields) <= 6:
                raise ValueError("Pozycja samolotu nie zawiera aktualnej wysokości.")
            fields[6] = str(flight_level_ft)
            result[index] = ":".join(fields)
            found_aircraft_state = True
            break

    if not found_aircraft_state:
        raise ValueError("Blok lotu nie zawiera wysokości początkowej samolotu.")
    return result


def position_at_distance(
    center: tuple[float, float],
    distance_nm: float,
    bearing_degrees: float,
) -> tuple[float, float]:
    earth_radius_nm = 3440.065
    latitude, longitude = map(math.radians, center)
    distance = distance_nm / earth_radius_nm
    bearing = math.radians(bearing_degrees)

    destination_latitude = math.asin(
        math.sin(latitude) * math.cos(distance)
        + math.cos(latitude) * math.sin(distance) * math.cos(bearing)
    )
    destination_longitude = longitude + math.atan2(
        math.sin(bearing) * math.sin(distance) * math.cos(latitude),
        math.cos(distance) - math.sin(latitude) * math.sin(destination_latitude),
    )
    return math.degrees(destination_latitude), math.degrees(destination_longitude)


def random_spawn_position(
    center: tuple[float, float],
    minimum_distance_nm: float,
    maximum_distance_nm: float,
    bearing_degrees: float | None = None,
) -> tuple[float, float]:
    distance_nm = random.uniform(minimum_distance_nm, maximum_distance_nm)
    if bearing_degrees is None:
        bearing_degrees = random.uniform(0, 360)
    return position_at_distance(center, distance_nm, bearing_degrees)


def stand_position_back_from_heading(
    position: tuple[float, float],
    heading_units: int,
    distance_meters: float,
) -> tuple[float, float]:
    heading_degrees = heading_units * 360 / 4096
    reverse_bearing = (heading_degrees + 180) % 360
    distance_nm = distance_meters / 1852
    return position_at_distance(position, distance_nm, reverse_bearing)


def initial_bearing(
    origin: tuple[float, float], destination: tuple[float, float]
) -> float:
    latitude1, longitude1 = map(math.radians, origin)
    latitude2, longitude2 = map(math.radians, destination)
    longitude_difference = longitude2 - longitude1
    y = math.sin(longitude_difference) * math.cos(latitude2)
    x = (
        math.cos(latitude1) * math.sin(latitude2)
        - math.sin(latitude1) * math.cos(latitude2) * math.cos(longitude_difference)
    )
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def flight_route_points(block: list[str]) -> list[str]:
    for line in block:
        if line.startswith("$ROUTE:"):
            return line.partition(":")[2].split()
    raise ValueError("Blok lotu nie zawiera trasy.")


def set_arrival_plan_route_to_entry(block: list[str]) -> list[str]:
    route_points = flight_route_points(block)
    if not route_points:
        raise ValueError("Trasa przylotu nie zawiera punktu wlotowego do TMA.")

    result = list(block)
    for index, line in enumerate(result):
        if not line.startswith("$FP"):
            continue
        prefix, separator, _ = line.partition(":/V:")
        if not separator:
            raise ValueError("Plan lotu przylotu nie zawiera pola trasy /V.")
        result[index] = f"{prefix}:/V:DCT {route_points[0]}"
        return result
    raise ValueError("Blok przylotu nie zawiera planu lotu.")


def distance_nm(
    origin: tuple[float, float], destination: tuple[float, float]
) -> float:
    latitude1, longitude1 = map(math.radians, origin)
    latitude2, longitude2 = map(math.radians, destination)
    latitude_difference = latitude2 - latitude1
    longitude_difference = longitude2 - longitude1
    haversine = (
        math.sin(latitude_difference / 2) ** 2
        + math.cos(latitude1)
        * math.cos(latitude2)
        * math.sin(longitude_difference / 2) ** 2
    )
    return 2 * 3440.065 * math.asin(math.sqrt(haversine))


def local_nm_coordinates(position: tuple[float, float]) -> tuple[float, float]:
    latitude_scale = 60
    longitude_scale = 60 * math.cos(math.radians(AIRPORT_POSITION[0]))
    return (
        (position[1] - AIRPORT_POSITION[1]) * longitude_scale,
        (position[0] - AIRPORT_POSITION[0]) * latitude_scale,
    )


def point_inside_eprz_tma(position: tuple[float, float]) -> bool:
    point_x, point_y = local_nm_coordinates(position)
    outline = [local_nm_coordinates(vertex) for vertex in EPRZ_TMA_OUTLINE]
    inside = False
    previous_x, previous_y = outline[-1]
    for current_x, current_y in outline:
        if (current_y > point_y) != (previous_y > point_y):
            crossing_x = (
                (previous_x - current_x)
                * (point_y - current_y)
                / (previous_y - current_y)
                + current_x
            )
            if point_x < crossing_x:
                inside = not inside
        previous_x, previous_y = current_x, current_y
    return inside


def distance_to_eprz_tma_nm(position: tuple[float, float]) -> float:
    point_x, point_y = local_nm_coordinates(position)
    outline = [local_nm_coordinates(vertex) for vertex in EPRZ_TMA_OUTLINE]
    minimum_distance = math.inf
    for index, start in enumerate(outline):
        end = outline[(index + 1) % len(outline)]
        segment_x = end[0] - start[0]
        segment_y = end[1] - start[1]
        segment_length_squared = segment_x**2 + segment_y**2
        fraction = (
            (point_x - start[0]) * segment_x
            + (point_y - start[1]) * segment_y
        ) / segment_length_squared
        fraction = min(1.0, max(0.0, fraction))
        closest_x = start[0] + fraction * segment_x
        closest_y = start[1] + fraction * segment_y
        minimum_distance = min(
            minimum_distance,
            math.hypot(point_x - closest_x, point_y - closest_y),
        )
    return minimum_distance


def position_at_tma_clearance(
    bearing_degrees: float, clearance_nm: float
) -> tuple[float, float]:
    if not point_inside_eprz_tma(AIRPORT_POSITION):
        raise ValueError("Lotnisko EPRZ musi leżeć wewnątrz konturu TMA.")

    previous_radius = 0.0
    outside_radius = None
    for step in range(1, 241):
        radius = step * 0.5
        position = position_at_distance(AIRPORT_POSITION, radius, bearing_degrees)
        if not point_inside_eprz_tma(position):
            outside_radius = radius
            break
        previous_radius = radius
    if outside_radius is None:
        raise ValueError("Nie znaleziono przecięcia kierunku z granicą TMA EPRZ.")

    low_radius = previous_radius
    high_radius = outside_radius + clearance_nm + 5
    high_position = position_at_distance(
        AIRPORT_POSITION, high_radius, bearing_degrees
    )
    while distance_to_eprz_tma_nm(high_position) < clearance_nm:
        high_radius += clearance_nm
        high_position = position_at_distance(
            AIRPORT_POSITION, high_radius, bearing_degrees
        )

    for _ in range(40):
        middle_radius = (low_radius + high_radius) / 2
        position = position_at_distance(
            AIRPORT_POSITION, middle_radius, bearing_degrees
        )
        if (
            point_inside_eprz_tma(position)
            or distance_to_eprz_tma_nm(position) < clearance_nm
        ):
            low_radius = middle_radius
        else:
            high_radius = middle_radius
    return position_at_distance(AIRPORT_POSITION, high_radius, bearing_degrees)


def arrival_spawn_position(
    profile: list[str], target_distance_nm: float
) -> tuple[tuple[float, float], int]:
    route_points = flight_route_points(profile)
    first_point = route_points[0]
    if first_point not in ARRIVAL_ROUTE_POINTS:
        original_position = flight_initial_position(profile)
        bearing = initial_bearing(AIRPORT_POSITION, original_position)
        spawn_position = position_at_distance(
            AIRPORT_POSITION, target_distance_nm, bearing
        )
        heading = round(((bearing + 180) % 360) * 4096 / 360) % 4096
        return spawn_position, heading
    first_position = ARRIVAL_ROUTE_POINTS[first_point]
    next_position = (
        ARRIVAL_ROUTE_POINTS[route_points[1]]
        if len(route_points) > 1 and route_points[1] in ARRIVAL_ROUTE_POINTS
        else AIRPORT_POSITION
    )
    inbound_bearing = initial_bearing(first_position, next_position)
    outbound_bearing = (inbound_bearing + 180) % 360
    if distance_nm(AIRPORT_POSITION, first_position) >= target_distance_nm:
        spawn_position = first_position
    else:
        low_distance_nm = 0.0
        high_distance_nm = target_distance_nm * 2
        for _ in range(40):
            middle_distance_nm = (low_distance_nm + high_distance_nm) / 2
            candidate = position_at_distance(
                first_position, middle_distance_nm, outbound_bearing
            )
            if distance_nm(AIRPORT_POSITION, candidate) < target_distance_nm:
                low_distance_nm = middle_distance_nm
            else:
                high_distance_nm = middle_distance_nm
        spawn_position = position_at_distance(
            first_position, (low_distance_nm + high_distance_nm) / 2,
            outbound_bearing,
        )

    heading_degrees = initial_bearing(spawn_position, first_position)
    heading_units = round(heading_degrees * 4096 / 360) % 4096
    return spawn_position, heading_units


def non_rnav_spawn_position() -> tuple[tuple[float, float], int]:
    queue_bearings = [
        initial_bearing(AIRPORT_POSITION, ARRIVAL_ROUTE_POINTS[point])
        for point in RNAV_QUEUE_ENTRY_POINTS
    ]
    while True:
        bearing = random.uniform(0, 360)
        if all(
            abs((bearing - queue_bearing + 180) % 360 - 180)
            >= NON_RNAV_QUEUE_CLEARANCE_DEGREES
            for queue_bearing in queue_bearings
        ):
            break

    bearing = random.uniform(0, 360)
    distance = random.uniform(NON_RNAV_MIN_DISTANCE_NM, NON_RNAV_MAX_DISTANCE_NM)
    position = position_at_tma_clearance(bearing, distance)

    heading = round(
        initial_bearing(position, ARRIVAL_ROUTE_POINTS["RSW"]) * 4096 / 360
    ) % 4096
    return position, heading


def flight_initial_position(block: list[str]) -> tuple[float, float]:
    for line in block:
        if line.startswith("@N:"):
            fields = line.split(":")
            if len(fields) <= 5:
                raise ValueError("Pozycja samolotu nie zawiera współrzędnych.")
            return float(fields[4]), float(fields[5])
    raise ValueError("Blok lotu nie zawiera pozycji początkowej samolotu.")


def aircraft_category(block: list[str]) -> str:
    aircraft_type = flight_plan_aircraft_type(block)
    if aircraft_type is None:
        raise ValueError("Blok lotu nie zawiera typu samolotu w planie lotu.")

    aircraft_code = aircraft_type.split("/", 1)[0]
    try:
        return AIRCRAFT_CODE_CATEGORIES[aircraft_code]
    except KeyError as error:
        raise ValueError(
            f"Brak klasy ICAO dla typu samolotu {aircraft_code}."
        ) from error


def set_departure_flight_level(
    block: list[str], wrong_level_probability: int
) -> list[str]:
    destination = flight_plan_destination(block)
    if destination not in AIRPORT_LONGITUDES:
        raise ValueError(
            f"Brak współrzędnych lotniska docelowego {destination}, "
            "nie można określić prawidłowej parzystości poziomu lotu."
        )

    eastbound = AIRPORT_LONGITUDES[destination] > AIRPORT_LONGITUDES[AIRPORT]
    result = list(block)
    for index, line in enumerate(result):
        if not line.startswith("$FP"):
            continue
        fields = line.split(":")
        if len(fields) <= 9:
            raise ValueError("Plan lotu nie zawiera poziomu i lotniska docelowego.")
        try:
            flight_level = int(fields[8])
        except ValueError as error:
            raise ValueError(
                f"Nieprawidłowy poziom lotu w planie: {fields[8]}."
            ) from error
        if flight_level % 1000:
            raise ValueError(
                f"Poziom lotu musi być podany w pełnych tysiącach stóp: "
                f"{fields[8]}."
            )

        has_odd_thousands = (flight_level // 1000) % 2 == 1
        if has_odd_thousands != eastbound:
            flight_level += 1000
        if random.random() < wrong_level_probability / 100:
            flight_level += 1000

        fields[8] = str(flight_level)
        result[index] = ":".join(fields)
        return result
    raise ValueError("Blok odlotu nie zawiera planu lotu.")


def block_callsign(block: list[str]) -> str:
    for line in block:
        if line.startswith("@N:"):
            fields = line.split(":")
            if len(fields) > 1:
                return fields[1]
    raise ValueError("Blok lotu nie zawiera poprawnej linii @N.")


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


def ensure_unique_squawks(blocks: list[list[str]]) -> list[list[str]]:
    used_squawks = identifiers(blocks, 2)
    seen_squawks = set()
    result = []
    for block in blocks:
        updated_block = list(block)
        for index, line in enumerate(updated_block):
            if not line.startswith("@N:"):
                continue
            fields = line.split(":")
            if len(fields) <= 2:
                break

            squawk = fields[2]
            if squawk not in {"0000", "1000"} and squawk in seen_squawks:
                fields[2] = next_squawk(used_squawks)
                updated_block[index] = ":".join(fields)
                squawk = fields[2]
            if squawk not in {"0000", "1000"}:
                seen_squawks.add(squawk)
            break
        result.append(updated_block)
    return result


def set_scenario_eobts(blocks: list[list[str]]) -> list[list[str]]:
    result = []
    for block in blocks:
        updated_block = list(block)
        for index, line in enumerate(updated_block):
            if line.startswith("$FP"):
                fields = line.split(":")
                if len(fields) <= 6:
                    raise ValueError("Plan lotu nie zawiera pola EOBT.")
                fields[6] = "0000"
                updated_block[index] = ":".join(fields)
                break
        result.append(updated_block)
    return result


def scenario_output_paths(output_path: Path, scenario_count: int) -> list[Path]:
    if scenario_count < 1:
        raise ValueError("Liczba scenariuszy musi wynosić co najmniej 1.")
    if scenario_count == 1:
        return [output_path]
    return [
        output_path.with_name(f"{output_path.stem}_{index}{output_path.suffix}")
        for index in range(1, scenario_count + 1)
    ]


def next_callsign(used: set[str], aircraft_type: str | None) -> str:
    if aircraft_type == "PA34/L":
        while True:
            callsign = "SP" + "".join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ", k=3))
            if callsign not in used:
                used.add(callsign)
                return callsign

    if aircraft_type is None:
        raise ValueError("Nie można dobrać callsignu bez typu samolotu.")
    aircraft_code = aircraft_type.split("/", 1)[0]
    compatible_airlines = [
        prefix
        for prefix, supported_types in AIRLINE_AIRCRAFT_TYPES.items()
        if aircraft_code in supported_types
    ]
    if not compatible_airlines:
        raise ValueError(
            f"Brak realistycznego callsignu dla typu samolotu {aircraft_code}."
        )

    while True:
        prefix = random.choice(compatible_airlines)
        suffix_style = random.randrange(3)
        if suffix_style == 0:
            suffix = f"{random.randint(100, 999)}"
        elif suffix_style == 1:
            suffix = f"{random.randint(1, 9)}{''.join(random.choices('ABCDEFGHIJKLMNOPQRSTUVWXYZ', k=2))}"
        else:
            suffix = f"{random.randint(10, 99)}{random.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ')}"
        callsign = prefix + suffix
        if callsign not in used:
            used.add(callsign)
            return callsign


def make_flight(
    source: list[str],
    start_minute: int | None,
    used_callsigns: set[str],
    used_squawks: set[str],
    spawn_position: tuple[float, float] | None = None,
    spawn_heading: int | None = None,
) -> list[str]:
    result = list(source)
    source_callsign = block_callsign(source)
    callsign = next_callsign(
        used_callsigns, flight_plan_aircraft_type(source)
    )
    result = replace_identifier(result, source_callsign, callsign)

    squawk = next_squawk(used_squawks) if start_minute is not None else "0000"
    for index, line in enumerate(result):
        if line.startswith("@N:"):
            fields = line.split(":")
            fields[2] = squawk
            if spawn_position is not None:
                fields[4] = f"{spawn_position[0]:.7f}"
                fields[5] = f"{spawn_position[1]:.7f}"
            if spawn_heading is not None:
                fields[8] = str(spawn_heading)
            result[index] = ":".join(fields)
            break

    if start_minute is None:
        return [line for line in result if not line.startswith("START:")]
    return set_block_start(result, start_minute)


def assign_departure_profiles(
    departures: list[list[str]],
    departure_count: int,
) -> list[tuple[tuple[str, float, float, str, int], list[str]]]:
    if departure_count == 0:
        return []

    category_ranks = {category: index for index, category in enumerate("ABCDEF")}
    profiles_by_exit: dict[str, list[list[str]]] = {}
    for profile in departures:
        exit_point = departure_exit_point(profile)
        profiles_by_exit.setdefault(exit_point, []).append(profile)
    if not profiles_by_exit:
        raise ValueError("Brak dostępnych punktów wylotu z TMA w profilach odlotów.")

    exit_points = list(profiles_by_exit)
    random.shuffle(exit_points)
    if departure_count < len(exit_points):
        exit_points = exit_points[:departure_count]

    large_exit_points = {
        exit_point
        for exit_point, profiles in profiles_by_exit.items()
        if all(
            category_ranks[aircraft_category(profile)] >= category_ranks["D"]
            for profile in profiles
        )
    }
    exit_counts = {exit_point: 0 for exit_point in profiles_by_exit}
    for exit_point in exit_points:
        exit_counts[exit_point] = 1

    large_count = sum(exit_counts[point] for point in large_exit_points)
    if large_count > MAX_LARGE_AIRCRAFT:
        raise ValueError(
            "Liczba różnych punktów wylotu wymagałaby przekroczenia limitu "
            f"{MAX_LARGE_AIRCRAFT} dużych samolotów."
        )

    remaining = departure_count - sum(exit_counts.values())
    while remaining:
        eligible_exit_points = [
            point
            for point in profiles_by_exit
            if point not in large_exit_points
            or large_count < MAX_LARGE_AIRCRAFT
        ]
        if not eligible_exit_points:
            raise ValueError(
                f"Nie można wygenerować więcej niż {MAX_LARGE_AIRCRAFT} "
                "dużych samolotów."
            )
        lowest_count = min(exit_counts[point] for point in eligible_exit_points)
        least_used = [
            point
            for point in eligible_exit_points
            if exit_counts[point] == lowest_count
        ]
        selected_exit = random.choice(least_used)
        exit_counts[selected_exit] += 1
        if selected_exit in large_exit_points:
            large_count += 1
        remaining -= 1

    selected_profiles = []
    large_count = 0
    for exit_point, count in exit_counts.items():
        for _ in range(count):
            profile_options = profiles_by_exit[exit_point]
            if large_count >= MAX_LARGE_AIRCRAFT:
                profile_options = [
                    profile
                    for profile in profile_options
                    if category_ranks[aircraft_category(profile)]
                    < category_ranks["D"]
                ]
            if not profile_options:
                raise ValueError(
                    "Brak profilu samolotu zgodnego z rozkładem punktów "
                    "wylotu i limitem dużych samolotów."
                )
            profile = random.choice(profile_options)
            selected_profiles.append(profile)
            if category_ranks[aircraft_category(profile)] >= category_ranks["D"]:
                large_count += 1

    random.shuffle(selected_profiles)
    selected_profiles.sort(
        key=lambda profile: category_ranks[aircraft_category(profile)],
        reverse=True,
    )
    assignments: list[
        tuple[tuple[str, float, float, str, int], list[str]]
    ] = []

    def assign_stands(index: int) -> bool:
        if index == len(selected_profiles):
            return True

        profile = selected_profiles[index]
        profile_rank = category_ranks[aircraft_category(profile)]
        aircraft_type = flight_plan_aircraft_type(profile)
        if aircraft_type is None:
            raise ValueError("Blok odlotu nie zawiera typu samolotu w planie lotu.")
        aircraft_code = aircraft_type.split("/", 1)[0]
        used_stands = [stand for stand, _ in assignments]
        compatible_stands = [
            stand
            for stand in PARKING_STANDS
            if category_ranks[stand[3]] >= profile_rank
            and (
                aircraft_code != "B744"
                or stand[0] in B744_ALLOWED_STANDS
            )
            and all(stand[0] != used[0] for used in used_stands)
        ]
        random.shuffle(compatible_stands)
        for stand in compatible_stands:
            assignments.append((stand, profile))
            if assign_stands(index + 1):
                return True
            assignments.pop()
        return False

    if not assign_stands(0):
        raise ValueError(
            "Nie można przypisać zbalansowanych tras do dostępnych stanowisk "
            "z zachowaniem ograniczeń."
        )
    random.shuffle(assignments)
    return assignments


def shuffled_profile_order(
    profiles: list[list[str]], delay_non_rnav: bool = False
) -> list[int]:
    profile_order = list(range(len(profiles)))
    if not delay_non_rnav:
        random.shuffle(profile_order)
        return profile_order

    non_rnav_profiles = [
        index
        for index, block in enumerate(profiles)
        if flight_plan_aircraft_type(block) != "PA34/L"
    ]
    rnav_profiles = [
        index
        for index, block in enumerate(profiles)
        if flight_plan_aircraft_type(block) == "PA34/L"
    ]
    if not non_rnav_profiles:
        raise ValueError("Potrzebny jest co najmniej jeden profil inny niż PA34/L.")

    random.shuffle(non_rnav_profiles)
    if not rnav_profiles:
        return non_rnav_profiles

    first_profiles = (non_rnav_profiles * 3)[:3]
    remaining_profiles = [
        index for index in range(len(profiles)) if index not in first_profiles
    ]
    random.shuffle(remaining_profiles)
    return first_profiles + remaining_profiles


def generate_scenario(
    text: str,
    arrival_count: int,
    interval: int,
    departure_count: int = 0,
    wrong_level_probability: int = 10,
) -> str:
    if arrival_count < 0:
        raise ValueError("Liczba przylotów nie może być ujemna.")
    if interval < 1:
        raise ValueError("Odstęp między przylotami musi wynosić co najmniej 1 minutę.")
    if departure_count < 0:
        raise ValueError("Liczba odlotów nie może być ujemna.")
    if not 0 <= wrong_level_probability <= 100:
        raise ValueError("Prawdopodobieństwo błędnego poziomu musi wynosić 0–100%.")

    header, blocks = split_scenario(text)
    arrivals = [block for block in blocks if flight_plan_destination(block) == AIRPORT]
    departures = [block for block in blocks if flight_plan_destination(block) != AIRPORT]
    if arrival_count and not arrivals:
        raise ValueError(f"Szablon nie zawiera przylotów do {AIRPORT}.")
    if departure_count and not departures:
        raise ValueError(f"Szablon nie zawiera profili odlotów z {AIRPORT}.")
    if departure_count > MAX_DEPARTURES:
        raise ValueError(
            f"Maksymalnie można wygenerować {MAX_DEPARTURES} odlotów "
            "z uwzględnieniem dostępności stanowisk."
        )

    used_callsigns = identifiers(blocks, 1)
    used_squawks = identifiers(blocks, 2)
    generated_flights: dict[str, list[list[str]]] = {
        "arrivals": [],
        "departures": [],
    }
    non_rnav_arrivals = [
        profile
        for profile in arrivals
        if flight_plan_aircraft_type(profile) == "PA34/L"
    ]
    rnav_arrivals = [
        profile
        for profile in arrivals
        if flight_plan_aircraft_type(profile) != "PA34/L"
    ]
    non_rnav_position = None
    if arrival_count >= 4:
        if not non_rnav_arrivals:
            raise ValueError("Szablon nie zawiera profilu przylotu non-RNAV PA34/L.")
        if not rnav_arrivals:
            raise ValueError("Do wygenerowania non-RNAV potrzebne są 3 profile RNAV.")
        non_rnav_position = random.randrange(3, arrival_count)

    arrival_distance_nm = random.uniform(
        FIRST_ARRIVAL_MIN_DISTANCE_NM, FIRST_ARRIVAL_MAX_DISTANCE_NM
    )
    profile_order: list[int] = []
    rnav_arrival_count = 0
    previous_rnav_profile: list[str] | None = None
    previous_rnav_alt_ft: int | None = None
    for index in range(arrival_count):
        if index == non_rnav_position:
            profile = random.choice(non_rnav_arrivals)
            profile = set_flight_plan_level(profile, random.choice((11000, 12000)))
            spawn_position, spawn_heading = non_rnav_spawn_position()
        else:
            if (
                not profile_order
                or rnav_arrival_count % len(profile_order) == 0
            ):
                profile_order = shuffled_profile_order(rnav_arrivals)
            profile_index = profile_order[rnav_arrival_count % len(profile_order)]
            profile = rnav_arrivals[profile_index]
            if (
                rnav_arrival_count
                and previous_rnav_profile is not None
                and previous_rnav_alt_ft is not None
            ):
                arrival_distance_nm += (
                    effective_arrival_speed_knots(
                        previous_rnav_profile, previous_rnav_alt_ft
                    )
                    * interval
                    / 60
                )
            spawn_position, spawn_heading = arrival_spawn_position(
                profile, arrival_distance_nm
            )
            route_points = flight_route_points(profile)
            first_point = route_points[0] if route_points else None
            if first_point in ARRIVAL_ROUTE_POINTS:
                dist_to_entry_nm = distance_nm(
                    spawn_position, ARRIVAL_ROUTE_POINTS[first_point]
                )
            else:
                dist_to_entry_nm = (
                    0.0
                    if point_inside_eprz_tma(spawn_position)
                    else distance_to_eprz_tma_nm(spawn_position)
                )
            arrival_alt_ft = arrival_altitude_for_distance_nm(dist_to_entry_nm)
            profile = set_rnav_arrival_level(profile, arrival_alt_ft)
            previous_rnav_profile = profile
            previous_rnav_alt_ft = arrival_alt_ft
            rnav_arrival_count += 1
        profile = set_arrival_plan_route_to_entry(profile)
        generated_flights["arrivals"].append(
            make_flight(
                profile,
                0,
                used_callsigns,
                used_squawks,
                spawn_position,
                spawn_heading,
            )
        )

    departure_assignments = assign_departure_profiles(departures, departure_count)
    for (_, latitude, longitude, _, heading), profile in departure_assignments:
        profile = set_departure_flight_level(profile, wrong_level_probability)
        aircraft_position = stand_position_back_from_heading(
            (latitude, longitude), heading, STAND_BACK_OFFSET_METERS
        )
        generated_flights["departures"].append(
            make_flight(
                profile,
                None,
                used_callsigns,
                used_squawks,
                aircraft_position,
                heading,
            )
        )

    output_blocks = []
    inserted_flights = {"arrivals": False, "departures": False}
    for block in blocks:
        flight_type = (
            "arrivals" if flight_plan_destination(block) == AIRPORT else "departures"
        )
        if not inserted_flights[flight_type]:
            output_blocks.extend(generated_flights[flight_type])
            inserted_flights[flight_type] = True
    for flight_type, generated in generated_flights.items():
        if not inserted_flights[flight_type]:
            output_blocks.extend(generated)

    output_blocks = ensure_unique_squawks(output_blocks)
    output_blocks = set_scenario_eobts(output_blocks)
    output_lines = header[:]
    for block in output_blocks:
        output_lines.extend(block)
    return "\n".join(output_lines).rstrip() + "\n"


def prompt_integer(
    label: str, default: int, minimum: int, maximum: int | None = None
) -> int:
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
        if maximum is not None and number > maximum:
            print(f"Wartość musi wynosić najwyżej {maximum}.")
            continue
        return number


def application_directory() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def run_gui() -> None:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title("Generator scenariuszy EPRZ")
    root.resizable(False, False)
    resource_directory = Path(
        getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)
    )
    root.iconbitmap(str(resource_directory / "generator.ico"))

    frame = ttk.Frame(root, padding=16)
    frame.grid(sticky="nsew")

    # domyślne ustawienia
    arrivals_var = tk.StringVar(value="6")
    interval_var = tk.StringVar(value="3")
    departures_var = tk.StringVar(value="7")
    wrong_level_probability_var = tk.StringVar(value="0")
    scenario_count_var = tk.StringVar(value="1")
    default_output = (
        application_directory()
        / "example"
        / "EPRZ_TWR_27.txt"
    )
    output_var = tk.StringVar(value=str(default_output))

    ttk.Label(frame, text="Liczba przylotów:").grid(
        row=0, column=0, sticky="w", padx=(0, 12), pady=5
    )
    ttk.Entry(frame, textvariable=arrivals_var, width=12).grid(
        row=0, column=1, sticky="w", pady=5
    )
    ttk.Label(frame, text="Odstęp (minuty):").grid(
        row=1, column=0, sticky="w", padx=(0, 12), pady=5
    )
    ttk.Entry(frame, textvariable=interval_var, width=12).grid(
        row=1, column=1, sticky="w", pady=5
    )
    ttk.Label(frame, text="Liczba odlotów:").grid(
        row=2, column=0, sticky="w", padx=(0, 12), pady=5
    )
    ttk.Entry(frame, textvariable=departures_var, width=12).grid(
        row=2, column=1, sticky="w", pady=5
    )
    ttk.Label(frame, text="Błędny poziom lotu (%):").grid(
        row=3, column=0, sticky="w", padx=(0, 12), pady=5
    )
    ttk.Entry(frame, textvariable=wrong_level_probability_var, width=12).grid(
        row=3, column=1, sticky="w", pady=5
    )
    ttk.Label(frame, text="Liczba scenariuszy:").grid(
        row=4, column=0, sticky="w", padx=(0, 12), pady=5
    )
    ttk.Entry(frame, textvariable=scenario_count_var, width=12).grid(
        row=4, column=1, sticky="w", pady=5
    )
    ttk.Label(frame, text="Plik wynikowy:").grid(
        row=5, column=0, sticky="w", padx=(0, 12), pady=5
    )
    ttk.Entry(frame, textvariable=output_var, width=42).grid(
        row=5, column=1, sticky="ew", pady=5
    )

    def choose_output() -> None:
        current_output = Path(output_var.get().strip() or default_output)
        selected = filedialog.asksaveasfilename(
            parent=root,
            title="Zapisz scenariusz jako",
            initialdir=str(current_output.parent),
            initialfile=current_output.name,
            defaultextension=".txt",
            filetypes=(("Pliki tekstowe", "*.txt"), ("Wszystkie pliki", "*.*")),
        )
        if selected:
            output_var.set(selected)

    ttk.Button(frame, text="Zapisz jako...", command=choose_output).grid(
        row=5, column=2, padx=(8, 0), pady=5
    )

    def generate() -> None:
        try:
            arrival_count = int(arrivals_var.get())
            interval = int(interval_var.get())
            departure_count = int(departures_var.get())
            wrong_level_probability = int(wrong_level_probability_var.get())
            scenario_count = int(scenario_count_var.get())
            if arrival_count < 0:
                raise ValueError("Liczba przylotów nie może być ujemna.")
            if interval < 1:
                raise ValueError("Odstęp musi wynosić co najmniej 1 minutę.")
            if departure_count < 0:
                raise ValueError("Liczba odlotów nie może być ujemna.")
            if scenario_count < 1:
                raise ValueError("Liczba scenariuszy musi wynosić co najmniej 1.")

            output_value = output_var.get().strip()
            if not output_value:
                choose_output()
                output_value = output_var.get().strip()
                if not output_value:
                    return

            output_paths = scenario_output_paths(Path(output_value), scenario_count)
            existing_paths = [path for path in output_paths if path.exists()]
            if existing_paths and not messagebox.askyesno(
                "Pliki już istnieją",
                "Czy nadpisać istniejące pliki?\n"
                + "\n".join(str(path) for path in existing_paths),
                parent=root,
            ):
                return

            scenarios = [
                generate_scenario(
                    BUILTIN_TEMPLATE,
                    arrival_count,
                    interval,
                    departure_count,
                    wrong_level_probability,
                )
                for _ in output_paths
            ]
            output_paths[0].parent.mkdir(parents=True, exist_ok=True)
            for output_path, scenario in zip(output_paths, scenarios):
                output_path.write_text(scenario, encoding="utf-8")
        except (OSError, ValueError) as error:
            messagebox.showerror(
                "Nie udało się wygenerować scenariusza",
                str(error),
                parent=root,
            )
            return

        messagebox.showinfo(
            "Gotowe",
            (
                f"Zapisano {scenario_count} scenariuszy:\n"
                + "\n".join(str(path) for path in output_paths)
                + "\n\n"
                f"Przyloty: {arrival_count}, odstęp: {interval} min\n"
                f"Odloty: {departure_count}"
            ),
            parent=root,
        )

    ttk.Button(frame, text="Generuj scenariusz", command=generate).grid(
        row=7, column=1, sticky="e", pady=(14, 0)
    )
    root.mainloop()


def main() -> None:
    if len(sys.argv) == 1:
        run_gui()
        return

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, help="Ścieżka do pliku scenariusza")
    parser.add_argument("--arrivals", type=int, help="Liczba przylotów")
    parser.add_argument("--interval", type=int, help="Odstęp między przylotami w minutach")
    parser.add_argument("--departures", type=int, help="Liczba odlotów")
    parser.add_argument(
        "--scenarios", type=int, help="Liczba niezależnych scenariuszy do wygenerowania"
    )
    parser.add_argument(
        "--wrong-level-probability",
        type=int,
        help="Prawdopodobieństwo błędnego poziomu lotu w procentach (0-100)",
    )
    parser.add_argument("--output", type=Path, help="Ścieżka pliku wynikowego")
    args = parser.parse_args()

    if args.template is not None:
        if not args.template.is_file():
            raise FileNotFoundError(f"Nie znaleziono pliku szablonu: {args.template}")
        template_text = args.template.read_text(encoding="utf-8")
        default_output = args.template.with_name(
            f"{args.template.stem}_generated{args.template.suffix}"
        )
    else:
        template_text = BUILTIN_TEMPLATE
        default_output = Path.cwd() / "EPRZ_TWR_3_27_generated.txt"

    arrival_count = args.arrivals
    if arrival_count is None:
        arrival_count = prompt_integer("Liczba przylotów", 6, 0)
    interval = args.interval
    if interval is None:
        interval = prompt_integer("Odstęp między przylotami (minuty)", 7, 1)
    departure_count = args.departures
    if departure_count is None:
        departure_count = prompt_integer("Liczba odlotów", 2, 0)
    wrong_level_probability = args.wrong_level_probability
    if wrong_level_probability is None:
        wrong_level_probability = prompt_integer(
            "Prawdopodobieństwo błędnego poziomu lotu (%)", 0, 0, 100
        )
    scenario_count = args.scenarios
    if scenario_count is None:
        scenario_count = prompt_integer("Liczba scenariuszy", 1, 1)

    output = args.output or default_output
    output_paths = scenario_output_paths(output, scenario_count)
    existing_paths = [path for path in output_paths if path.exists()]
    if existing_paths:
        existing = "\n".join(str(path) for path in existing_paths)
        raise FileExistsError(f"Plik już istnieje, wybierz inne nazwy:\n{existing}")

    scenarios = [
        generate_scenario(
            template_text,
            arrival_count,
            interval,
            departure_count,
            wrong_level_probability,
        )
        for _ in output_paths
    ]
    output_paths[0].parent.mkdir(parents=True, exist_ok=True)
    for output_path, scenario in zip(output_paths, scenarios):
        output_path.write_text(scenario, encoding="utf-8")
    print(f"Zapisano {scenario_count} scenariuszy:")
    print("\n".join(str(path) for path in output_paths))
    print(f"Przyloty: {arrival_count}, odstęp: {interval} min")
    print(f"Odloty: {departure_count} (uruchamiane przez mentora)")


if __name__ == "__main__":
    main()