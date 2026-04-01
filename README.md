# TB-Vehicle

SolidWorks CAD repository for the test-bench vehicle.

## Repository Structure

```text
TB-Vehicle/
|-- cad/
|   |-- assemblies/
|   |   |-- custom/      # your assemblies (17)
|   |   `-- assi/        # ASSI assembly files (1)
|   |-- parts/
|   |   |-- custom/      # your parts (44)
|   |   |-- assi/        # ASSI part files (5)
|   |   `-- toolbox/     # SolidWorks Toolbox/standard hardware parts (19)
|   `-- exports/
|       `-- *.step       # neutral CAD export files (1)
|-- docs/
|   |-- drawings/        # PDFs and technical drawings
|   `-- media/           # project images and GIFs
|-- README.md
`-- .gitattributes
```

## Ownership

- Your work: everything in `cad/assemblies/custom/` and `cad/parts/custom/`.
- Not your work:
1. All files in `cad/assemblies/assi/` and `cad/parts/assi/`
2. All files in `cad/parts/toolbox/`

## File Types

- `*.SLDASM`: SolidWorks assemblies
- `*.SLDPRT`: SolidWorks parts
- `*.step`: exchange/export geometry

## Notes

- The repository is now folderized so files are not mixed in the root directory.
- If any assembly opens with missing references, run SolidWorks reference update or Pack and Go once to refresh file paths.
