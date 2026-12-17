"""Fit every page of one large CMU item to the existing request budget offline."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from correspondence.config import load_config
from correspondence.images import fit_request
from correspondence.prompt import known_correspondents
from correspondence.review import people
from correspondence.storage import Store, atomic_json
from scripts.cmu_collections import COLLECTIONS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--letter', required=True)
    parser.add_argument('--config', required=True)
    parser.add_argument('--guide', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    store = Store('local/full-collection')
    inventory = store.latest('inventory')
    letter = next((row for row in inventory['letters'] if row['letter_id'] == args.letter and row['active']), None)
    if not letter or letter['hints'].get('folder') not in {row['batch'] for row in COLLECTIONS.values()}:
        raise ValueError('The selected ID does not belong to the active CMU batch.')
    config, request = fit_request(inventory, letter, load_config(args.config),
                                  reading_guide=args.guide.read_text(encoding='utf-8-sig').strip(),
                                  correspondents=known_correspondents(people(store)))
    atomic_json(args.output, config.public())
    dimensions = f'at up to {config.max_edge:,} pixels on the longest edge' if config.max_edge else 'at full resolution'
    print(f"Prepared all {len(letter['image_ids'])} ordered pages {dimensions} "
          f"({request['estimated_bytes']:,} estimated request bytes). No service request was made.")


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        sys.exit(str(error))
