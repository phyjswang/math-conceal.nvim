"""Run from the repo root with Python + Pillow; optionally pass the service binary."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image


# Use real slot documents and deterministic cell geometry (11 pt at 288 ppi = 44 px).
lua = r'''
vim.opt.runtimepath:prepend(vim.fn.getcwd())
require("math-conceal.image.state").cell_size = function() return 10, 20 end
local wrapper = require("math-conceal.image.wrapper")
local function slot(open, close, delimiter, header)
  local source = open .. [[\frac{x_i}{y_j}]] .. close
  local track = { source = source, object_kind = "math", row = 0, end_row = 0,
    col = 0, end_col = #source, source_facts = { delimiter = delimiter } }
  local ctx = { source_kind = "markdown", wrapper = "mitex", header = header or "" }
  local config = { math_baseline_pt = 11 }
  local doc = wrapper.build_slot_document(track, ctx, config)
  if delimiter == "dollar_block" or header then
    -- These slots must still use the ordinary, unmodified one-row wrapper.
    local prefix, suffix = wrapper.inline_wrap(config, 1)
    assert(doc:find(prefix .. wrapper.editor_size_prelude(config), 1, true) and doc:sub(-#suffix) == suffix)
  end
  return doc
end
local docs = { dollar = slot("$", "$", "dollar_inline"), paren = slot("\\(", "\\)", "paren_inline"),
  display = slot("$$", "$$", "dollar_block") }
slot("$", "$", "dollar_inline", "// user header")
io.write(vim.json.encode(docs))
'''

binary = sys.argv[1] if len(sys.argv) > 1 else "service/target/release/typst-concealer-service"
with tempfile.TemporaryDirectory() as root:
    script = Path(root, "slots.lua")
    script.write_text(lua)
    docs = json.loads(subprocess.check_output(["nvim", "--headless", "-u", "NONE", "-i", "NONE", "-l", script]))
    # Give overflowing ink somewhere to paint, without changing its position in the row.
    docs["reference"] = docs["dollar"].replace("clip: true", "clip: false").replace("y: 0pt", "y: 11pt")
    request = dict(
        type="render_formulas", request_id="ink", cache_key="ink", context_id="ink", context_rev=1,
        context_source='#set text(top-edge: "ascender", bottom-edge: "descender")',
        root=root, inputs={}, output_dir=root, ppi=288,
        nodes=[dict(node_id=k, node_rev=1, kind="math", source=v) for k, v in docs.items()],
    )
    output = subprocess.check_output([binary], input=json.dumps(request) + '\n{"type":"shutdown"}\n', text=True)
    masks = {}
    for line in output.splitlines():
        response = json.loads(line)
        if response.get("request_id") == "ink":
            assert response.get("path"), response
            with Image.open(response["path"]) as img:
                masks[response["node_id"]] = img.getchannel("A")
    ref = masks["reference"]
    for name in ("dollar", "paren"):
        mask = masks[name]
        bounds = mask.getbbox()
        assert mask.height == 44 and bounds and 0 < bounds[1] < bounds[3] < 44, (name, mask.size, bounds)
        assert bounds[3] - bounds[1] <= 0.82 * mask.height + 2  # outward pixel rounding
        assert ref.size == (mask.width, 132)
        assert ref.getbbox() == (bounds[0], bounds[1] + 44, bounds[2], bounds[3] + 44)
        assert ref.crop((0, 44, mask.width, 88)).tobytes() == mask.tobytes(), name
    assert masks["display"].getbbox() and masks["display"].height > 44
print("markdown-inline-ink-ok")
