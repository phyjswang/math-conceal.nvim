-- Run: nvim --headless -u NONE -i NONE -l scripts/test-image-raster-scale.lua
vim.opt.runtimepath:prepend(vim.fn.getcwd())
local state = require("math-conceal.image.state")
local grid = require("math-conceal.image.grid")
local function check(got, want)
  assert(vim.deep_equal(got, want), vim.inspect(got) .. " ~= " .. vim.inspect(want))
end

-- Without reported geometry, scale fallback PPI; the aspect-based grid needs no pixel metrics.
check(state.render_ppi({ ppi = 144, raster_scale = 2 }), 288)
check({ grid.natural_dimensions("inline", 1, 100, 20) }, { 10, 1 })

for _, scale in ipairs({ 1, 2, 1 }) do
  local config = { raster_scale = scale, math_baseline_pt = 12 }
  state.set_cell_size(10, 20, config)
  check({ state.cell_size() }, { 10, 20 })
  check(state.render_ppi(config), 120 * scale)
  check({ grid.natural_dimensions("block", 3, 180 * scale, 60 * scale) }, { 18, 3 })
  check({ grid.natural_dimensions("inline", 1, 50 * scale, 20 * scale) }, { 5, 1 })
  check({ grid.preview_dimensions(180 * scale, 60 * scale) }, { 18, 3 })
end
print("image-raster-scale-ok")
