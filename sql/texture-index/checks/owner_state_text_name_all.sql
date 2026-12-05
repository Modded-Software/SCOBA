-- Host test: a text is named by the state field of every owner row more.
UPDATE text SET uses = uses + (SELECT COUNT(*) FROM owner) WHERE id = ?
