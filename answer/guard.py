"""Start a model-written script with file access limited to what it needs.

    python guard.py <data cache folder> <script.py>

An audit hook (sys.addaudithook, which a script cannot remove) refuses:
- reading a file or listing a folder outside the run folder, the data cache,
  Python's own folders, the temp folder and the system font folders;
- writing outside the run folder and the temp folder.

So a script cannot look at other runs, the repository, .env or the user's
home folder. Checking whether a path exists is still possible (no audit event).
This file imports nothing from the repository, so it runs before any model code.
"""

import os
import runpy
import sys
import sysconfig
import tempfile


def _real(p) -> str:
    return os.path.normcase(os.path.realpath(p))


def _inside(path: str, roots) -> bool:
    return any(path == r or path.startswith(r.rstrip(os.sep) + os.sep) for r in roots)


def _roots(cache: str, run_dir: str):
    temp = [tempfile.gettempdir()]
    if os.environ.get("MPLCONFIGDIR"):
        temp.append(os.environ["MPLCONFIGDIR"])
    python = {sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix,
              *(v for v in sysconfig.get_paths().values())}
    fonts = []
    if os.name == "nt":
        fonts.append(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
        if os.environ.get("LOCALAPPDATA"):
            fonts.append(os.path.join(os.environ["LOCALAPPDATA"], "Microsoft", "Windows", "Fonts"))
    else:
        fonts += ["/usr/share/fonts", "/usr/local/share/fonts", "/Library/Fonts",
                  "/System/Library/Fonts", os.path.expanduser("~/.fonts"),
                  os.path.expanduser("~/.local/share/fonts"), "/etc/fonts", "/dev/null"]
    write = [_real(p) for p in [run_dir, *temp]]
    read = write + [_real(p) for p in [cache, *python, *fonts]]
    return read, write


def _writes(mode, flags) -> bool:
    if isinstance(mode, str) and mode != "r":
        return any(c in mode for c in "wax+")
    if isinstance(flags, int):
        return bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC))
    return False


def install(cache: str, run_dir: str) -> None:
    read, write = _roots(cache, run_dir)

    def refuse(what, path):
        raise PermissionError(
            f"{what} {path!r} is not allowed: scripts may read only the run folder (OUT) "
            "and the downloaded tables (DATA), and write only in OUT")

    def hook(event, args):
        if event == "open":
            path, mode, flags = args
            if path is None or isinstance(path, int):
                return
            real = _real(os.fsdecode(path))
            if _writes(mode, flags):
                if not _inside(real, write):
                    refuse("Writing", os.fsdecode(path))
            elif not _inside(real, read):
                refuse("Reading", os.fsdecode(path))
        elif event in ("os.listdir", "os.scandir", "glob.glob", "glob.glob/2"):
            path = args[0] if args else "."
            if path is None:
                path = "."
            if isinstance(path, int):
                return
            if not _inside(_real(os.fsdecode(path)), read):
                refuse("Listing", os.fsdecode(path))
        elif event in ("os.rename", "os.remove", "os.rmdir", "os.mkdir", "os.symlink",
                       "os.link", "os.truncate", "shutil.copyfile", "shutil.rmtree"):
            for path in args[:2]:
                if isinstance(path, (str, bytes, os.PathLike)) and \
                        not _inside(_real(os.fsdecode(path)), write):
                    refuse("Changing", os.fsdecode(path))

    sys.addaudithook(hook)


def main() -> None:
    cache, script = sys.argv[1], sys.argv[2]
    script = os.path.abspath(script)
    run_dir = os.path.dirname(script)
    sys.argv = [script, *sys.argv[3:]]
    sys.path[0] = run_dir
    install(cache, run_dir)
    runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    main()
