-- The viewer's reader: every texture of a dataset with its kind, no states.
SELECT asset, kind FROM texture WHERE game = ? AND dataset = ? ORDER BY asset
