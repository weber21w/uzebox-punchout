"""Hash large cartridge artifacts without loading another copy into memory."""
import hashlib

def sha256_file(path):
 digest=hashlib.sha256()
 with path.open('rb') as source:
  for chunk in iter(lambda:source.read(262144),b''):digest.update(chunk)
 return digest.hexdigest()
