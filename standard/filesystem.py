import re,struct,subprocess,hashlib
STOCK_SHA = "a6d97396d265c9df9ae7fcedc23df34fd1b1f7da30f2e0100f887380007f0073"
def file_hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


MARK = b"#\n# START OF DATA - DO NOT MODIFY\n#\n"


def read_fs(image, pseudo):
    subprocess.run(["unsquashfs", "-processors", "2", "-no-progress",
                    "-pf", pseudo, image], check=True)
    files = {}
    with pseudo.open("rb") as f:
        lines = []
        for line in f:
            if line == b"#\n":
                if line + f.readline() + f.readline() != MARK:
                    raise ValueError("Unexpected pseudo file separator")
                break
            lines.append(line.rstrip(b"\n"))
        else:
            raise ValueError("Missing SquashFS data section")
        start = f.tell()
        for line in lines:
            name, meta = re.split(rb"(?<!\\) ", line, maxsplit=1)
            path = name.decode("utf-8")
            if path in files:
                raise ValueError(f"Duplicate entry {path}")
            data = None
            if meta.startswith(b"R "):
                meta, size, offset, sparse = meta.rsplit(b" ", 3)
                if sparse != b"0":
                    raise ValueError(f"Unexpected sparse file {path}")
                f.seek(start + int(offset))
                data = f.read(int(size))
                if len(data) != int(size):
                    raise ValueError(f"Short read at {path}")
            elif not meta.startswith((b"D ", b"S ", b"L ")):
                raise ValueError(f"Unexpected entry type at {path}")
            files[path] = (meta, data)
    return files


def write_fs(files, pseudo, image, timestamp):
    offset = 0
    with pseudo.open("wb") as f:
        for path, (meta, data) in files.items():
            if data is not None:
                meta += f" {len(data)} {offset} 0".encode()
                offset += len(data)
            f.write(path.encode() + b" " + meta + b"\n")
        f.write(MARK)
        for _, data in files.values():
            if data is not None:
                f.write(data)
    subprocess.run(["mksquashfs", "-", image, "-pf", pseudo, "-noappend",
                    "-comp", "lzo", "-Xcompression-level", "9", "-b", "131072", "-processors", "2",
                    "-mkfs-time", str(timestamp), "-no-progress", "-exit-on-error",
                    "-quiet"], check=True)


