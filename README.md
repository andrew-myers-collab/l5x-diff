# l5x-diff

[![ci](https://github.com/andrew-myers-collab/l5x-diff/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/l5x-diff/actions/workflows/ci.yml)

A PLC change request needs a clear list of what changed in the logic. A plain text diff of two L5X (XML) exports is noisy: rung numbers shift when one rung is inserted, attribute order moves between exports, and CDATA wraps every comment. `l5x-diff` reads two full controller L5X exports, matches tags, programs, routines, rungs, ST lines, and alarms by name and by content, and prints one record per real change. Use the report in a change control file or in a code review. The report lists differences only. It does not replace a review and does not prove that a change is safe.

## Quick start

Python 3.12 or newer. Standard library only, so there is nothing to install.

```
python -m l5x_diff diff samples/line_v1.L5X samples/line_v2.L5X
```

Other commands:

```
python -m l5x_diff diff OLD.L5X NEW.L5X --format md --out CHANGES.md
python -m l5x_diff diff OLD.L5X NEW.L5X --format json --only rung,line
python -m l5x_diff summary OLD.L5X NEW.L5X --format json
python -m l5x_diff codes
python tools/gen_samples.py          # write the synthetic samples again
python -m unittest discover -s tests -t .
```

Options of `diff`: `--format text|md|json`, `--out FILE`, `--ignore-comments` (drops D023), `--ignore-descriptions` (drops D004, D012, D016), `--only KINDS` (comma list of `controller,tag,program,routine,rung,line,alarm,datatype,aoi`).

Exit codes (`diff` and `summary`): `0` no change record, `1` at least one change record, `2` usage error or a file that is not readable as L5X (D090). `codes` always exits 0.

## What the tool reads

All other elements are ignored.

- Root `RSLogix5000Content`: `SchemaRevision`, `SoftwareRevision`, `TargetType` (must be `Controller`).
- `Controller@Name`, `ProcessorType`, `MajorRev`, `MinorRev`.
- `DataTypes/DataType@Name` and `AddOnInstructionDefinitions/AddOnInstructionDefinition@Name` (names only).
- `Tags/Tag` in controller scope and program scope: `Name`, `TagType`, `DataType`, `AliasFor`, `ExternalAccess`, child `Description`.
- Alarm tags (`ALARM_DIGITAL`, `ALARM_ANALOG`): `Data[@Format="Alarm"]`, `AlarmAnalogParameters` attributes `HHEnabled`, `HEnabled`, `LEnabled`, `LLEnabled`, and `AlarmConfig/Messages/Message@Type` (`DM`, `HH`, `H`, `L`, `LL`) with child `Text`.
- `Programs/Program@Name` with `Description`, and `Routines/Routine@Name@Type`.
- `RLLContent/Rung@Number` with `Comment` and `Text`; `STContent/Line@Number`.
- `FBD` and `SFC` routines: the SHA-256 of the canonical XML (C14N 2.0) of the content element.

Safety: a file with `<!DOCTYPE` or `<!ENTITY`, a file over 50 MB, a file that is not UTF-8, bad XML, a wrong root, or a `TargetType` other than `Controller` gives D090 and exit 2. The tool never resolves DTDs or entities and never writes an L5X file.

## Code table

| Code | Kind | Meaning |
|---|---|---|
| D001 | tag | tag added |
| D002 | tag | tag removed |
| D003 | tag | tag attribute changed (one record per field: `TagType`, `DataType`, `AliasFor`, `ExternalAccess`) |
| D004 | tag | tag description changed |
| D005 | tag | tag name changed only in letter case |
| D010 | program | program added |
| D011 | program | program removed |
| D012 | program | program description changed |
| D013 | routine | routine added |
| D014 | routine | routine removed |
| D015 | routine | routine type changed (no rung compare then) |
| D016 | routine | routine description changed |
| D020 | rung | rung added |
| D021 | rung | rung removed |
| D022 | rung | rung text changed; detail lists `+operand` (only in new) and `-operand` (only in old) |
| D023 | rung | rung comment changed |
| D024 | rung | rung moved (same text, new position); an ST line move also uses D024 with kind `line` |
| D025 | line | ST line added |
| D026 | line | ST line removed |
| D027 | line | ST line changed |
| D028 | routine | FBD or SFC content changed (hash compare) |
| D030 | alarm | alarm message text changed (one record per message type) |
| D031 | alarm | alarm limit enable changed (one record per limit) |
| D040 | datatype | data type added or removed (`field` is `added` or `removed`) |
| D041 | aoi | add-on instruction added or removed (`field` is `added` or `removed`) |
| D050 | controller | controller attribute changed (`SoftwareRevision`, `ProcessorType`, `MajorRev`, `MinorRev`) |
| D090 | file | file not readable as L5X; exit 2, no report |

## How rungs are aligned

For each routine in both files, the tool makes list A (old) and list B (new) of normalized rung texts. Normalized means stripped, with each run of whitespace collapsed to one space; CDATA and plain text are equal.

1. `difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes()` gives `equal`, `insert`, `delete`, and `replace` blocks.
   - `equal`: the rung is the same; only the comment is compared (D023).
   - `insert`: D020 per new rung. `delete`: D021 per old rung.
   - `replace`: pair old and new rungs in order. A pair with a character ratio of 0.5 or more is D022; a pair below 0.5 is D021 plus D020. Extra rungs in the block are D021 or D020.
2. Moves: a D021 and a D020 in the same routine with equal text become one D024. They are matched in old-number order, one to one.

ST lines use the same steps with D025, D026, and D027.

Example. Old rungs 0 to 3 are `A B C D`. New rungs 0 to 4 are `A X B C D`. A text diff shows every rung from 1 on as changed, because the numbers shift. `l5x-diff` gives one record:

```
D020 rung     P/R rung - -> 1   added  X
```

If the new rungs are `A C D B` instead, the result is one move:

```
D024 rung     P/R rung 1 -> 3   moved
```

## Sample output

`python -m l5x_diff diff samples/line_v1.L5X samples/line_v2.L5X` (exit code 1):

```
old: line_v1.L5X  sha256 b28e04259706  rev 33.01  controller DEMO_PLC1
new: line_v2.L5X  sha256 861e794a14f0  rev 34.01  controller DEMO_PLC1
old sha256: b28e0425970623de9be08364f516a6714eb3ae1f828861f8d6cfd35bc2c5b44b
new sha256: 861e794a14f099e79626f139c07294f301dd5aba51695bfd563e4f4c0f5cb3d1

[controller]
D001 tag      Aux_Run   added  BOOL
D002 tag      Old_Spare   removed  BOOL
D003 tag      Line_Speed   DataType changed  INT -> DINT
D004 tag      HMI_Setpoint   description changed  "Line speed setpoint from HMI" -> "Line speed setpoint from operator panel"
D005 tag      Motor_Run   name changed  motor_run -> Motor_Run
D030 alarm    Tank_Level_Alm   H changed  "Tank level high" -> "Tank level high - check inlet valve"
D031 alarm    Tank_Level_Alm   LLEnabled changed  false -> true
D040 datatype Recipe_Data   added
D050 controller DEMO_PLC1   SoftwareRevision changed  33.01 -> 34.01

[MainProgram/Calc]
D025 line     MainProgram/Calc line - -> 4   added  Calc_Done := 1;
D027 line     MainProgram/Calc line 0 -> 0   text changed  "Line_Rate := Line_Speed * 2;" -> "Line_Rate := Line_Speed * 3;"

[MainProgram/Diag]
D013 routine  MainProgram/Diag   added  RLL

[MainProgram/MainRoutine]
D020 rung     MainProgram/MainRoutine rung - -> 2   added  XIC(Line_Enable)ONS(Start_Storage)OTE(Start_Pulse);
D021 rung     MainProgram/MainRoutine rung 5 -> -   removed  XIC(Old_Spare)OTE(Spare_Out);
D022 rung     MainProgram/MainRoutine rung 4 -> 5   text changed  +Aux_Run -Motor_Run
D023 rung     MainProgram/MainRoutine rung 3 -> 4   comment changed  "Guard check" -> "Guard door check before start"
D024 rung     MainProgram/MainRoutine rung 6 -> 8   moved

[MainProgram/OldTest]
D014 routine  MainProgram/OldTest   removed  RLL

[Packaging]
D012 program  Packaging   description changed  "Case packer" -> "Case packer and labeler"

changes: 19 (added 5, removed 3, changed 10, moved 1)
```

Rung and line paths show `old number -> new number`; `-` means the rung or line is not in that file. Records are grouped by program, then routine (controller scope first), and sorted by code inside a group.

`samples/line_v1_reformatted.L5X` has the same content as `line_v1.L5X`, with reversed attribute order, mixed CDATA and plain text, and extra whitespace. The diff of the two files gives `changes: 0` and exit 0.

### Planted changes (v1 to v2)

`tools/gen_samples.py` plants exactly these 19 changes. The test `test_demo_changes` checks the same list.

| Code | Object | Field |
|---|---|---|
| D001 | Aux_Run | added |
| D002 | Old_Spare | removed |
| D003 | Line_Speed | DataType (`INT` to `DINT`) |
| D004 | HMI_Setpoint | description |
| D005 | Motor_Run | name (`motor_run` to `Motor_Run`) |
| D030 | Tank_Level_Alm | H |
| D031 | Tank_Level_Alm | LLEnabled (`false` to `true`) |
| D040 | Recipe_Data | added |
| D050 | DEMO_PLC1 | SoftwareRevision (`33.01` to `34.01`) |
| D025 | MainProgram/Calc line - -> 4 | added |
| D027 | MainProgram/Calc line 0 -> 0 | text |
| D013 | MainProgram/Diag | added |
| D020 | MainProgram/MainRoutine rung - -> 2 | added |
| D021 | MainProgram/MainRoutine rung 5 -> - | removed |
| D022 | MainProgram/MainRoutine rung 4 -> 5 | text (`+Aux_Run -Motor_Run`) |
| D023 | MainProgram/MainRoutine rung 3 -> 4 | comment |
| D024 | MainProgram/MainRoutine rung 6 -> 8 | moved |
| D014 | MainProgram/OldTest | removed |
| D012 | Packaging | description |

## Using the Markdown report in a change record

```
python -m l5x_diff diff OLD.L5X NEW.L5X --format md --out CHANGES.md
```

`CHANGES.md` starts with a table of both files (file name, full SHA-256, controller, software revision), then has one table per program (controller scope first) with the columns Code, Object, Field, Old, New. Attach it to the change record. The SHA-256 values tie the report to the exact exports that were compared. For a CI job, use `--format json`: the keys are sorted and the line ends are `\n`, so the stored report is stable.

## Design notes

- Content alignment: rungs and ST lines are matched by text, not by number. An inserted rung gives one D020 and no record for the rungs that shift.
- Normalization: text is stripped and each run of whitespace becomes one space before any compare. Attribute order and indentation never make a change.
- Case rules: Logix names are not case sensitive. Tags, programs, routines, data types, and AOIs match by lower-case name. A tag name that differs only in letter case gives D005. Data type, tag type, alias, and access values also compare without case.
- Hash compare for FBD and SFC: the tool does not interpret these routines. It hashes the canonical XML (Python `ElementTree.canonicalize`, C14N 2.0) of the content element, so attribute order and indentation do not change the hash. Any other difference gives one D028 for the routine.
- Operand detail (D022): identifiers `[A-Za-z_][A-Za-z0-9_.]*` that are not directly followed by `(` are operands; instruction mnemonics are skipped. The comparison is not case sensitive.
- Every report (text, Markdown, JSON, summary) holds the SHA-256 of both input files. File names are shown without their folder.
- Security: the parser is `xml.etree.ElementTree`. Input with a DTD or entity declaration is refused before parsing.

## Limits

- L5K text exports are not read.
- Partial exports (program, routine, or rung exports) are refused; only `TargetType="Controller"` is read.
- No rename detection: a rename shows as a remove plus an add.
- No user-defined data type (UDT) member diff and no AOI internals; only names added or removed.
- FBD and SFC: whole-routine hash compare only, no detail.
- Tag initial values (`Data` other than the alarm configuration) are not compared.
- No three-way merge, no HTML report, no writing or merging of L5X files.
- No connection to a controller or to vendor software.
- Rungs in added or removed routines are not listed one by one.

## References

- Logix 5000 Controllers Import/Export Reference Manual, publication 1756-RM014 (element and attribute names only).
- W3C Extensible Markup Language (XML) 1.0, Fifth Edition (2008); W3C Canonical XML 2.0 (2013).
- Python `difflib` documentation (SequenceMatcher).

All data is synthetic. L5X is a vendor export format; this project is not affiliated with any vendor.
