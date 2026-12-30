"""Inspect Orca metadata or build one 5M plate. Use check.py paths for the extrusion envelope."""
import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

import mesh
import print_plan
import semantic_gate
from print_plan import PROCESS_KEYS, TUNING, OPTIONAL_SCALARS

ORCA = Path(os.environ.get("ORCASLICER_EXE") or shutil.which("orca-slicer") or "")
MACHINE = "Flashforge Adventurer 5M 0.4 Nozzle - Copy"
PROCESS = "0.20mm Standard @Flashforge AD5M 0.4 Nozzle - Copy"
PRESETS = {"PETG": "CR PETG", "PLA": "Job PLA"}
PLA_PARENT = "Generic PLA @Flashforge"
BED = "High Temp Plate"


def stage_settings(settings,process,filament):
    """Apply reviewed values only to isolated profile copies, including inherited settings."""
    keys=set(PROCESS_KEYS)|set(OPTIONAL_SCALARS)|{'travel_speed'}
    temperatures={'nozzle_temperature_initial_layer','nozzle_temperature'}
    if settings.keys()-keys-temperatures-set(print_plan.PROFILES):
        raise ValueError('unsupported extra AD5M settings, use an isolated MCP session')
    for path,fields in ((process,keys),(filament,temperatures)):
        profile=semantic_gate.load_json(path.read_bytes())
        if any(profile.get('post_process') or []):
            raise ValueError('unsupported post-processing')
        for key in fields & settings.keys():
            value=settings[key]
            if key in temperatures and not isinstance(value,list):
                raise ValueError(f'expected native AD5M profile type for {key}')
            profile[key]=value
        path.write_text(json.dumps(profile,ensure_ascii=False),encoding='utf8')


def build(folder, walls, files, material, plan=None):
    values,_,_=print_plan.read(plan)
    expected=dict(printer_settings_id=MACHINE,print_settings_id=PROCESS,filament_type=[material],
                  filament_settings_id=[PRESETS[material]],wall_loops=str(walls),
                  nozzle_diameter=["0.4"],layer_height="0.2",curr_bed_type=BED)
    if (values['mode']!='prepare' or values['scope']!='single' or '1' not in values['plates']
            or values['plates']['1']['local_settings']
            or any(values['settings'][k]!=v for k,v in expected.items())
            or {f.resolve() for f in files}!={Path(name).resolve() for name in values['inputs']}
            or Counter(values['plates']['1']['objects'])!=Counter(f.name for f in files)):
        raise ValueError('AD5M inputs or settings differ from reviewed print plan')
    if not ORCA.is_absolute() or not ORCA.is_file() or not files or not all(f.is_file() and f.suffix.lower() == ".stl" for f in files):
        raise ValueError("Set ORCASLICER_EXE to the absolute path of OrcaSlicer and check input STL paths")
    for path in dict.fromkeys(files):
        mesh.measure(path)
    if not os.environ.get("APPDATA"):
        raise ValueError("--ad5m requires Windows OrcaSlicer user profiles")
    data = Path(os.environ["APPDATA"], "OrcaSlicer")
    local = [("machine", MACHINE), ("process", PROCESS)]
    if material == "PETG":
        local.append(("filament", PRESETS[material]))
    presets = []
    for kind, name in local:
        found = list((data / "user").glob(f"*/{kind}/{name}.json"))
        if len(found) != 1:
            raise ValueError(f"Expected one local {kind} preset named {name}, got {len(found)}")
        preset = json.loads(found[0].read_bytes())
        if preset["name"] != name or any(preset.get("post_process") or []):
            raise ValueError(f"Check preset identity or post-processing in {found[0]}")
        presets.append(found[0])
    folder.mkdir(parents=True, exist_ok=False)
    # Orca resolves inherited profiles inside its loaded bundle. Standalone PLA JSON can silently yield zero density.
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        bundle = Path(tmp)
        user = bundle / "user" / "default"
        (bundle / "system").mkdir()
        for profile in (data / "system").glob("*.opc"):
            shutil.copyfile(profile, bundle / "system" / profile.name)
        for source in presets:
            dest = user / source.parent.name / source.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
        filament = user / "filament" / (PRESETS[material] + ".json")
        if material == "PLA":
            filament.parent.mkdir(parents=True)
            process = json.loads(presets[1].read_bytes())
            filament.write_text(json.dumps({"name": filament.stem, "from": "User", "inherits": PLA_PARENT,
                                            "version": process["version"],
                                            "filament_extruder_variant": process["print_extruder_variant"],
                                            "filament_settings_id": [filament.stem]}, indent=4), encoding="utf-8")
        stage_settings(values['settings'],user/'process'/(PROCESS+'.json'),filament)
        config = ";".join(str(user / kind / (name + ".json")) for kind, name in local[:2])
        subprocess.run([ORCA, "--datadir", bundle, "--load-settings", config,
                        "--load-filaments", filament, "--wall-loops", str(walls),
                        "--curr-bed-type", BED, "--orient", "0", "--arrange", "1", "--slice", "0", "--outputdir", folder,
                        "--export-3mf", "plate.3mf", *(f.resolve() for f in files)],
                       cwd=folder, check=True, timeout=600, stdout=subprocess.DEVNULL)
    return folder / "plate.3mf"


def meta(node):
    rows=node.findall("metadata")
    result={e.attrib["key"]: e.attrib["value"] for e in rows}
    if len(rows)!=len(result):
        raise ValueError("duplicate metadata key")
    return result


def local_process(obj):
    """Record process overrides at object and part level, including non-global keys."""
    return [['object' if child is obj else 'part:'+child.get('subtype','normal_part'),child.get('id'),key,value]
            for child in (obj,*obj.findall('part'))
            for key,value in sorted(meta(child).items())
            if key not in ('name','matrix','extruder') and not key.startswith('source_')]


def check_slots(z, number, nozzle_count):
    name = f'Metadata/plate_{number}.json'
    if name in z.namelist():
        info = json.loads(z.read(name))
        slots = info.get('filament_ids', [])
        if (not isinstance(slots, list) or any(str(v) != '0' for v in slots)
                or str(info.get('first_extruder', 0)) not in ('-1','0')):
            raise ValueError(f'Plate {number}: invalid filament slot in footprint')
    name = 'Metadata/filament_sequence.json'
    if name not in z.namelist():
        return
    row = json.loads(z.read(name)).get('plate_' + number, {})
    for key in ('sequence', 'nozzle_sequence', 'optimal_assignment'):
        # Single filament is slot 1 or inherited 0. Nozzle assignments are zero-based.
        allowed = ('0', '1') if key == 'sequence' else tuple(map(str, range(nozzle_count)))
        values = row.get(key, [])
        if not isinstance(values, list) or any(str(v) not in allowed for v in values):
            raise ValueError(f'Plate {number}: invalid slot in {key}')


def layer_commands(z, ids):
    name = 'Metadata/custom_gcode_per_layer.xml'
    if name not in z.namelist():
        return Counter()
    root = ET.fromstring(z.read(name))
    owners = {}
    for plate in root.iter('plate'):
        info = plate.find('plate_info')
        number = info.get('id') if info is not None else plate.get('id')
        owners.update(dict.fromkeys(plate.iter('layer'), number))
    commands = Counter()
    for row in root.iter('layer'):
        number = owners.get(row)
        if number in (None, '0'):
            if len(ids) != 1:
                raise ValueError('Ambiguous plate for layer command')
            number = next(iter(ids))
        commands[number, ET.canonicalize(ET.tostring(row, encoding='unicode'), strip_text=True)] += 1
    return commands


def height_records(z, name):
    if name not in z.namelist():
        return Counter()
    text = z.read(name).decode('utf-8-sig').strip()
    if name.endswith('.txt'):
        return Counter(line.strip() for line in text.splitlines() if line.strip())
    root = ET.fromstring(text)
    rows = list(root) if root.tag == 'objects' else [root]
    return Counter(ET.canonicalize(ET.tostring(row, encoding='unicode'), strip_text=True) for row in rows)


def same_scalar(value, actual):
    if isinstance(value, list):
        if len(value) != 1:
            return True  # Multi-value process settings need manual verification.
        value = value[0]
    expected = str(value)
    if expected.endswith('%') != actual.endswith('%'):
        return False
    try:
        a, b = float(expected.removesuffix('%')), float(actual.removesuffix('%'))
        return math.isfinite(a) and a == b
    except ValueError:
        return False


def plate_matches(key, value, declared):
    if key in (*OPTIONAL_SCALARS, *TUNING, 'layer_height', 'wall_loops', 'sparse_infill_density',
               'top_shell_layers', 'bottom_shell_layers', 'nozzle_diameter', 'filament_density'):
        return same_scalar(value, declared)
    if isinstance(value, list):
        return list(map(str,value)) == next(csv.reader([declared],delimiter=';',skipinitialspace=True))
    return str(value) == declared


def check_gcode(stream, settings, grams, checksum):
    relative_e = False
    last_e = 0.0
    layers = 0
    actual = {}
    motion = False
    digest = hashlib.md5(usedforsecurity=False) if checksum is not None else None
    profiles = ("printer_settings_id", "print_settings_id", "filament_settings_id", "filament_type", "nozzle_diameter")
    for line in stream:
        if digest is not None:
            digest.update(line)
        if line.strip()==b";LAYER_CHANGE":
            layers += 1
        elif not motion and not line.startswith(b";"):
            # Screen for positive E travel. This does not prove deposition quality.
            fields = line.partition(b";")[0].split()
            if not fields:
                continue
            cmd, *args = fields
            if cmd in (b"M82", b"M83"):
                relative_e = cmd == b"M83"
            elif cmd in (b"G0", b"G1", b"G2", b"G3", b"G92"):
                value = next((float(t[1:]) for t in args if t.startswith(b"E")), None)
                if value is None:
                    continue
                if not math.isfinite(value):
                    raise ValueError(f"{stream.name}: invalid extruder position, regenerate G-code")
                if cmd == b"G92":
                    last_e = value
                else:
                    delta = value if relative_e else value - last_e
                    last_e = last_e + value if relative_e else value
                    motion = bool(layers and delta > 0 and any(t.startswith((b"X", b"Y")) for t in args))
        elif line.startswith(b"; ") and b" = " in line:
            k, _, v = line[2:].decode("utf8", "replace").strip().partition(" = ")
            if k in OPTIONAL_SCALARS and k in settings and not same_scalar(settings[k], v):
                raise ValueError(f"{stream.name}: inconsistent {k} metadata")
            if k in TUNING and k in settings:
                expected=settings[k]
                allowed={sep.join(expected) for sep in ',;'} if isinstance(expected,list) else {str(expected)}
                if v not in allowed:
                    raise ValueError(f"{stream.name}: inconsistent {k} metadata")
            if k in PROCESS_KEYS or k in profiles or k in ("curr_bed_type", "total layers count", "total filament used [g]"):
                if k in actual and v!=actual[k]:
                    raise ValueError(f'{stream.name}: conflicting {k} metadata')
                actual[k] = v
    if not layers or actual.pop("total layers count", "") != str(layers):
        raise ValueError(f"{stream.name}: missing or inconsistent G-code layers")
    if not motion:
        raise ValueError(f"{stream.name}: no XY extrusion move after layer start, re-slice this plate")
    if not math.isclose(float(actual.get("total filament used [g]", "nan")), grams, abs_tol=0.01):
        raise ValueError(f"{stream.name}: filament mass disagrees with slice result, check plate mapping")
    for key in profiles:
        value = actual.get(key, "")
        if isinstance(settings[key], list):
            separator = "," if key == "nozzle_diameter" else ";"
            value = next(csv.reader([value], delimiter=separator, skipinitialspace=True))
        if value != settings[key]:
            raise ValueError(f"{stream.name}: {key} G-code={value}, project={settings[key]}, check profiles and re-slice")
    for key in (*PROCESS_KEYS, "curr_bed_type"):
        if actual.get(key) != settings[key]:
            raise ValueError(f"{stream.name}: {key} G-code={actual.get(key)}, project={settings[key]}")
    if digest is not None and digest.hexdigest().encode() != checksum.strip().lower():
        raise ValueError(f"{stream.name}: checksum mismatch, regenerate the sliced 3MF")
    return layers


def inspect(path, *, target=None, sliced=None, preserve_others=False):
    if preserve_others and (not target or sliced):
        raise ValueError('preservation requires an original project and target plate')
    with ZipFile(path) as z, ZipFile(sliced or path) as toolpaths:
        config = json.loads(z.read("Metadata/project_settings.config"))
        keys = ("printer_settings_id", "nozzle_diameter", "print_settings_id", "filament_settings_id", "filament_type",
                "filament_density", "curr_bed_type", *PROCESS_KEYS)
        settings = {k: config[k] for k in keys}
        settings.update({k:config[k] for k in TUNING if k in config})
        optional = {k:config[k] for k in OPTIONAL_SCALARS if k in config}
        settings["inherits_group"] = config.get("inherits_group", [])
        density = settings["filament_density"]
        if not density or len(density) != len(settings["filament_type"]) or any(
                not math.isfinite(float(x)) or float(x) <= 0 for x in density):
            raise ValueError("Invalid filament density. Reload the actual material profile and re-slice")
        model = ET.fromstring(z.read("Metadata/model_settings.config"))
        parts = {obj.attrib["id"]: meta(obj) for obj in model.findall("object")}
        slices = ET.fromstring(toolpaths.read("Metadata/slice_info.config")).findall("plate")
        layouts = model.findall("plate")
        by_id = {meta(p)["index"]: p for p in slices}
        ids = {meta(p)["plater_id"] for p in layouts}
        if len(ids) != len(layouts) or len(by_id) != len(slices) or not set(by_id) <= ids:
            raise ValueError("Ambiguous plate or slice IDs")
        if target is not None and target not in by_id:
            raise ValueError("Missing slice for authorized plate")
        if not layouts or (target is None and ids != set(by_id)):
            raise ValueError("Expected a slice result for every plate")
        preserved=set()
        if sliced:
            entries = toolpaths.namelist()
            expected = {f"Metadata/plate_{n}.gcode" for n in by_id}
            if len(entries) != len(set(entries)) or {n for n in entries if n.lower().endswith(".gcode")} != expected:
                raise ValueError("Ambiguous G-code entries in sliced_3mf")
            # Only a selective baseline can account for already sliced, untouched plates.
            if target and "Metadata/slice_info.config" in z.namelist():
                records=ET.fromstring(z.read("Metadata/slice_info.config")).findall("plate")
                preserved={meta(p)["index"] for p in records}
                if len(records)!=len(preserved) or not preserved <= ids-{target}:
                    raise ValueError("unexpected or stale editable slice records")
            allowed={f"Metadata/plate_{n}.gcode" for n in preserved}
            if {n for n in z.namelist() if n.lower().endswith(".gcode")} != allowed:
                raise ValueError("unexpected editable G-code, save the target without embedded paths")
            for row in layouts:
                info=meta(row)
                n=info['plater_id']
                if (info.get('gcode_file') or None) != (f'Metadata/plate_{n}.gcode' if n in preserved else None):
                    raise ValueError("inconsistent editable G-code mapping")
            if config != json.loads(toolpaths.read("Metadata/project_settings.config")):
                raise ValueError("Settings differ between project_save and sliced_3mf; re-export both")
            sliced_model=ET.fromstring(toolpaths.read("Metadata/model_settings.config"))
            rows = sliced_model.findall("plate")
            sliced_objects = {obj.attrib['id']:obj for obj in sliced_model.findall('object')}
            if len(sliced_objects)!=len(sliced_model.findall('object')):
                raise ValueError('duplicate sliced object IDs')
            maps = {meta(p)["plater_id"]: meta(p) for p in rows}
            exported={meta(p)['plater_id']:[meta(i) for i in p.findall('model_instance')] for p in rows}
            if len(rows) != len(maps) or set(maps) != set(by_id) or (target and set(maps) != {target}):
                raise ValueError("Export only the authorized plate with project_export format=sliced_3mf")
            # Sliced exports can omit editable data, but cannot introduce new commands.
            commands = layer_commands(toolpaths, maps)
            if commands and commands - layer_commands(z, ids):
                raise ValueError('Unexpected layer command in sliced_3mf')
            for name in ('Metadata/layer_config_ranges.xml', 'Metadata/layer_heights_profile.txt'):
                if name in entries and height_records(toolpaths, name) - height_records(z, name):
                    raise ValueError(f'Conflicting {name} in sliced_3mf')
        plates = []
        seen_gcode = set()
        for plate in layouts:
            info = meta(plate)
            n = info["plater_id"]
            # For a split export the baseline snapshot protects the other plates byte for byte.
            if preserve_others and n!=target:
                continue
            if n not in by_id:
                if n not in preserved and (info.get("gcode_file") or f"Metadata/plate_{n}.gcode" in z.namelist()):
                    raise ValueError(f"Plate {n}: G-code without slice record")
                names = [parts[meta(i)["object_id"]]["name"] for i in plate.findall("model_instance")]
                plates.append(dict(plate=n, name=info.get("plater_name",""), objects=names, sliced=False,
                                   preserved=n in preserved))
                continue
            result = by_id.pop(n)
            stats = meta(result)
            grams = float(stats["weight"])
            seconds = int(stats["prediction"])
            slots = result.findall("filament")
            if not slots or not math.isfinite(grams) or grams <= 0 or seconds < 0:
                raise ValueError(f"Plate {n}: missing filament or invalid mass/time, re-slice the plate")
            masses = [float(slot.attrib["used_g"]) for slot in slots]
            # Orca rounds each slot and the plate total separately to hundredths of a gram.
            tolerance = 0.005 * (len(masses) + 1) + 1e-9
            if any(not math.isfinite(x) or x < 0 for x in masses) or abs(sum(masses)-grams) > tolerance:
                raise ValueError(f"Plate {n}: slot weights disagree with plate mass, check the material mapping")
            types = settings["filament_type"]
            for filament in slots:
                index = int(filament.attrib["id"]) - 1
                if not 0 <= index < len(types) or filament.get("type") != types[index]:
                    raise ValueError(f"Plate {n}: filament type differs from project, check material and re-slice")
            instances = [meta(i) for i in plate.findall("model_instance")]
            if len({i['identify_id'] for i in instances})!=len(instances):
                raise ValueError(f'Plate {n}: duplicate instance identities')
            if sliced and exported[n]:
                # A plate-only export can renumber occurrences of the same object from zero.
                def ids(items):
                    return sorted((i['object_id'],int(i['instance_id']),i['identify_id']) for i in items)
                original=ids(instances)
                counts=Counter()
                local=[]
                for oid,_,label in original:
                    local.append((oid,counts[oid],label))
                    counts[oid]+=1
                if ids(exported[n]) not in (original,local):
                    raise ValueError(f'Plate {n}: inconsistent exported instance mapping')
            objects = result.findall("object")
            if not instances or stats["outside"] != "false" or any(o.get("skipped") != "false" for o in objects):
                raise ValueError(f"Plate {n} is empty, outside the bed or has skipped objects")
            if Counter(i["identify_id"] for i in instances) != Counter(o.attrib["identify_id"] for o in objects):
                raise ValueError(f"Plate {n} has mismatched project and slice object IDs")
            items = [parts[i["object_id"]] for i in instances]
            single = len(types) == 1 and target in (None, n)
            if single:
                nozzles = settings['nozzle_diameter']
                count = len(nozzles) if isinstance(nozzles, list) else 1
                if count==1:
                    sizes=[stats[key] for key in ('nozzle_diameters','nozzle_diameter') if key in stats]
                    sizes.extend(item.get('nozzle_diameter') for item in (*slots,*result.findall('nozzle'))
                                 if 'nozzle_diameter' in item.attrib)
                    if any(not same_scalar(nozzles,size) for size in sizes):
                        raise ValueError(f'Plate {n}: slice_info nozzle diameter differs from project')
                check_slots(z, n, count)
                if sliced:
                    check_slots(toolpaths, n, count)
            overrides = {obj["name"]: {k: obj[k] for k in PROCESS_KEYS if k in obj}
                         for obj in items if any(k in obj for k in PROCESS_KEYS)}
            local={}
            for oid in {item['object_id'] for item in instances}:
                source=model.find(f"object[@id='{oid}']")
                if changes:=local_process(source):
                    local[oid]=changes
                if single and any(meta(node).get('extruder', '0') not in ('0','1')
                                  for node in (source,*source.findall('part'))):
                    raise ValueError(f'Plate {n}: invalid filament slot for object or part {oid}')
                if sliced:
                    other=sliced_objects.get(oid)
                    if other is None:
                        if sliced_objects or changes:
                            raise ValueError(f'Plate {n}: missing exported object settings for {oid}')
                    elif ET.canonicalize(ET.tostring(source,encoding='unicode'),strip_text=True)!=ET.canonicalize(
                            ET.tostring(other,encoding='unicode'),strip_text=True):
                        raise ValueError(f'Plate {n}: object or part settings differ for {oid}')
            footprint = f"Metadata/plate_{n}.json"
            saved = json.loads(z.read(footprint)) if footprint in z.namelist() else {}
            if sliced:
                mapping = maps[n]
                filename = mapping["gcode_file"]
                if filename != f"Metadata/plate_{n}.gcode" or any(mapping.get(k) != v for k,v in info.items() if k!='gcode_file'):
                    raise ValueError(f"Plate {n}: different plate metadata or G-code mapping")
                exported_footprint = json.loads(toolpaths.read(footprint))
                if any(saved[k] != exported_footprint[k] for k in ("bbox_objects", "nozzle_diameter", "first_layer_time")):
                    raise ValueError(f"Plate {n}: mismatched footprints, save the project after slicing")
            else:
                filename = info["gcode_file"]
            if filename in seen_gcode:
                raise ValueError(f"Plate {n} reuses {filename}, re-slice each plate separately")
            seen_gcode.add(filename)
            sidecar = filename + ".md5"
            checksum = toolpaths.read(sidecar) if sliced or sidecar in toolpaths.namelist() else None
            with toolpaths.open(filename) as stream:
                expected = settings | optional
                plate_fields = maps[n] if sliced else info
                for key in expected.keys() & plate_fields.keys():
                    if not plate_matches(key, expected[key], plate_fields[key]):
                        raise ValueError(f'Plate {n}: {key} differs from project, verify plate override in Orca')
                bed=expected['curr_bed_type']
                # Known Orca footprint alias from the stock high-temperature plate export.
                accepted={bed,'hot_plate'} if bed=='High Temp Plate' else {bed}
                if (plate_fields.get('bed_type',bed) not in accepted
                        or saved.get('bed_type',None if sliced else bed) not in accepted
                        or sliced and exported_footprint.get('bed_type') not in accepted):
                    raise ValueError(f'Plate {n}: inconsistent bed_type, verify in Orca')
                layers = check_gcode(stream, expected, grams, checksum)
            plates.append(dict(plate=n, name=info.get("plater_name", ""),
                               objects=[obj["name"] for obj in items], overrides=overrides, local_settings=local,
                               layers=layers, seconds=seconds, grams=grams,
                               warnings=[w.attrib["msg"] for w in result.findall("warning")]))
        return dict(project=str(path), settings=settings, plates=plates)


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "Examples: --ad5m NEW_DIR --plan PLAN --material PETG --walls 4 Base.stl Lid.stl | --material PETG NEW_DIR/plate.3mf"))
    parser.add_argument("--plan",type=Path,help="Reviewed print plan directory for --ad5m")
    parser.add_argument("--ad5m", type=Path, metavar="NEW_DIR",
                        help="Build one plate with local 5M 0.4 mm, Standard 0.20 mm and High Temp Plate")
    parser.add_argument("--material", type=str.upper, choices=PRESETS,
                        help="Required for --ad5m: PETG (CR PETG) or PLA (Generic PLA @Flashforge). For a 3MF, check expected material.")
    parser.add_argument("--walls", type=int, help="Wall loops for --ad5m")
    parser.add_argument("files", type=Path, nargs="+", help="One sliced .3mf, or with --ad5m one STL per instance")
    args = parser.parse_args()
    try:
        if args.ad5m:
            if not args.material:
                parser.error("Confirm the material first, then specify --material PETG or --material PLA")
            if not args.walls or args.walls < 1:
                parser.error("--ad5m requires a positive --walls count")
            job = inspect(build(args.ad5m.resolve(), args.walls, args.files, args.material,args.plan))
            plan,_,_=print_plan.read(args.plan)
            print_plan.match(plan,job,'1',plan['revision'],'single')
            if args.material == "PLA" and PLA_PARENT not in job["settings"]["inherits_group"]:
                raise ValueError("Generic PLA @Flashforge was not loaded. Check local system profiles")
        else:
            if len(args.files) != 1 or args.walls is not None or args.plan or args.files[0].suffix.lower() != ".3mf":
                parser.error("Provide one sliced Orca .3mf, or use --ad5m NEW_DIR --walls N with STL files")
            job = inspect(args.files[0].resolve())
        if args.material and job["settings"]["filament_type"] != [args.material]:
            raise ValueError(f"Expected only {args.material}, found {job['settings']['filament_type']}. Check the approved material.")
        print(json.dumps(job, indent=2))
    except (OSError, ValueError, OverflowError, KeyError, csv.Error, ET.ParseError, BadZipFile, subprocess.SubprocessError) as error:
        parser.error(f"Build or inspection failed. Check files and settings. {error}")


if __name__ == "__main__":
    main()
