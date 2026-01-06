from pathlib import Path
from .benchmark import BenchmarkSet, BenchmarkItem
from datetime import datetime
import matplotlib.pyplot as plt


def make_full_html_report(files: list[Path], filename: Path):
    all_sets = [BenchmarkSet.fromjson_file(f) for f in files]

    items = _extract_items(all_sets)

    with filename.open("w") as output:
        print(_make_html(items), file=output)


def _extract_items(sets: list[BenchmarkSet]) -> dict[str, list[BenchmarkItem]]:
    output: dict[str, list[BenchmarkItem]] = {}
    for s in sets:
        for g in s.groups:
            for i in g.items:
                name = g.name + " " + i.name
                i_list = output.get(name, [])
                i_list.append(i)
                output[name] = i_list
    return output


def _make_html(items: dict[str, list[BenchmarkItem]]) -> str:
    title = f"Report {datetime.today()}"
    output = (
        "<html>"
        + f"<title>{title}</title>"
        + "<body>"
        + "\n\n".join(
            _output_plot(name, item_list) for name, item_list in items.items()
        )
        + "</body>"
        + "</html>"
    )
    return output


def _output_plot(name: str, items: list[BenchmarkItem]) -> str:
    filename = Path("_tmp.svg")
    output = f"\n<h2>{name}</h2>"
    fig, ax = plt.subplots()
    for item in items:
        ax.plot(item.sizes, item.times, label=item.name)
    ax.legend()
    ax.set_xlabel("Size")
    ax.set_ylabel("Time (s)")
    fig.tight_layout()
    fig.savefig(filename)
    with filename.open("r") as f:
        output += "\n" + str(f.read())
    filename.unlink()
    return output
