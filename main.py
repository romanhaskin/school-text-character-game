import sys

import CLI.Commands as Commands

import Infra.Display.characterWorker as characterWorker

from CLI.Presenter import Console
from Infra.Data import DataManager
from Infra.WebApi.WebWorker import WebWorker

def parse_arguments(tokens):

    args: list[str] = []
    opts: dict[str, str | bool] = {}

    i = 0
    while i < len(tokens):
        arg = tokens[i]
        if arg.startswith("-"):
            if i + 1 < len(tokens) and not tokens[i + 1].startswith("-"):
                opts[arg] = tokens[i + 1]
                i += 1
            else:
                opts[arg] = True
        else:
            args.append(arg)
        i += 1

    return args, opts

def main():

    args, opts = parse_arguments(sys.argv[1:])

    data = DataManager()
    web = WebWorker()

    def build(console):
        return Commands.shell(characterWorker.CharacterShell, console, data, web, "game")

    if not (opts.get("--cli") or opts.get("-cli")):
        from GUI.app import run_gui
        sys.exit(run_gui(build, data))

    build(Console()).run()

if __name__ == "__main__":
    main()
