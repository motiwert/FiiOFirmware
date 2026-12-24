"""Create stock Wi-Fi V2.73 with English UI and MonoFix 2."""
from pathlib import Path
import tempfile, os, sys, struct
import filesystem as fs
import english_ui as ui
from pcm_handoff import PLAYER, player_patch
from mono_fix import DECODER, fix_decoder

def build(stock, output):
    if fs.file_hash(stock) != fs.STOCK_SHA:
        raise ValueError('Requires original DISC V2.73 MainOS')
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        pseudo = Path(tmp)/'entries'
        image = Path(tmp)/'result'
        original = fs.read_fs(stock,pseudo)
        pseudo.unlink()
        expected = original.copy()
        for key, patch in [(PLAYER,player_patch),(DECODER,fix_decoder),
                           (ui.UI,ui.translate),(ui.SETTINGS,ui.settings)]:
            meta, body = original[key]
            expected[key] = meta, patch(body)
        with stock.open('rb') as f:
            stamp = struct.unpack_from('<I',f.read(12),8)[0]
        fs.write_fs(expected,pseudo,image,stamp)
        pseudo.unlink()
        print(fs.file_hash(image),image.stat().st_size)
        if image.stat().st_size > 81620992:
            raise ValueError('Exceeds stock size')
        actual = fs.read_fs(image,pseudo)
        if actual != expected:
            raise ValueError('Full readback failed')
        print(len(actual),'entries verified. Changed:',[k for k in actual if original[k]!=actual[k]])
        os.link(image,output)

if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
