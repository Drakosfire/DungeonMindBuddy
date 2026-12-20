"""Represent physical table cells on a logical grid without losing their origin."""

from dataclasses import dataclass

from .table_structure import rows


@dataclass(frozen=True)
class Cell:
    table: int
    row: int
    column: int
    text: str
    header: bool
    rowspan: int
    colspan: int


def grid(html):
    tables = {}
    for record in rows(html):
        number = record["table"]
        logical, index = tables.setdefault(number, ({}, 0))
        column = 0
        for source in record["cells"]:
            width = source["colspan"]
            height = source["rowspan"]
            if not width or not height:
                raise ValueError("Nonpositive cell span")
            while any((index, i) in logical for i in range(column, column + width)):
                column += 1
            cell = Cell(
                number, index, column, source["text"], source["header"], height, width
            )
            for i in range(index, index + height):
                for j in range(column, column + width):
                    if (i, j) in logical:
                        raise ValueError("Overlapping cell span")
                    logical[i, j] = cell
            column += width
        tables[number] = logical, index + 1
    return {number: cells for number, (cells, _) in tables.items()}


def header_path(cells, row, column):
    """Stack explicitly marked headers above a coordinate in source order."""
    return tuple(
        dict.fromkeys(
            cell
            for index in range(row)
            if (cell := cells.get((index, column))) and cell.header and cell.text
        )
    )


def column_headers(cells, row, column):
    """Use the source header band rather than TH elements in body rows."""
    first = cells.get((0, column))
    if first is None or not first.text:
        return ()
    second = cells.get((1, column))
    if (
        row > 1
        and first.header
        and first.colspan > 1
        and second
        and second.header
        and second.row == 1
        and second.text
    ):
        return first, second
    return (first,)


def row_variant(cells, row):
    """Return the nearest preceding named grouping row spanning columns."""
    for i in range(row - 1, 0, -1):
        head = cells.get((i, 0))
        if not head or not head.header or head.colspan < 2 or not head.text:
            continue
        if all(not c.text or c == head for (r, _), c in cells.items() if r == i):
            return head.text
    return ""
