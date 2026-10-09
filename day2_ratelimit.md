Tools of the day
Command	What it does
INCR key	Atomic +1. Returns new value. Creates key if missing.
EXPIRE key n	Set TTL.
SET key val NX EX n	Set only if not exists, with expiry — atomic lock.
SETEX key n val	Set with expiry in one shot.
EVAL script	Run a Lua script atomically (multiple commands, no interleaving).