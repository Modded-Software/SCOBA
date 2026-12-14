-- The viewer's reader: where every texture of a dataset lies, by asset.
SELECT asset, origin FROM origin WHERE game = ? AND dataset = ? ORDER BY asset
