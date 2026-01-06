from pathlib import Path
from .benchmark import BenchmarkSet, BenchmarkItem
from datetime import datetime
import matplotlib.pyplot as plt


def make_full_html_report(files: list[tuple[str, Path]], filename: Path):
    all_sets = [(name, BenchmarkSet.fromjson_file(f)) for name, f in files]

    items = _extract_items(all_sets)

    with filename.open("w") as output:
        print(_make_html(items), file=output)


def _extract_items(
    sets: list[tuple[str, BenchmarkSet]],
) -> dict[str, list[BenchmarkItem]]:
    output: dict[str, list[BenchmarkItem]] = {}
    for label, s in sets:
        for g in s.groups:
            for i in g.items:
                name = g.name + " " + i.name
                i.label = label  # type: ignore
                i.environment = s.environment  # type: ignore
                i_list = output.get(name, [])
                i_list.append(i)
                output[name] = i_list
    return output


def _make_html(items: dict[str, list[BenchmarkItem]]) -> str:
    title = f"Report {datetime.today()}"
    some_key = list(items.items())[0][0]
    configuration = [
        f"<h2>{i.label}</h2><pre>{i.environment}</pre>"  # type: ignore
        for i in items[some_key]
    ]
    output = (
        "<html>"
        + f"\n<title>{title}</title>"
        + "\n<body>"
        + "\n\n".join(
            _output_plot(name, item_list) for name, item_list in items.items()
        )
        + "\n<h1>Config</h1>"
        + "\n".join(configuration)
        + "\n</body>"
        + "\n</html>"
    )
    return output


def _output_plot(name: str, items: list[BenchmarkItem]) -> str:
    filename = Path("_tmp.svg")
    output = f"\n<h2>{name}</h2>"
    fig, ax = plt.subplots()
    for item in items:
        ax.plot(item.sizes, item.times, label=item.label)  # type: ignore
    ax.legend()
    ax.set_xlabel("Size")
    ax.set_ylabel("Time (s)")
    fig.tight_layout()
    fig.savefig(filename)
    with filename.open("r") as f:
        output += "\n" + str(f.read())
    filename.unlink()
    return output
