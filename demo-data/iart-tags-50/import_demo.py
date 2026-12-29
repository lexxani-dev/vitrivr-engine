"""Restore the portable demo into a NEW schema only.

Author: Vajihe Ansari
Version: 1.0.0
"""
import argparse
import json
import sys
from db_package import add_arguments, import_sql, load_package, mapped_files, query, schema_identifier, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser)
    args = parser.parse_args()
    schema_identifier(args.schema)
    manifest, images, tags = load_package(args.package_dir)
    files = mapped_files(images, args.images_root, args.engine_images_root)
    query(args, import_sql(args.schema, manifest, images, tags, files))
    print(json.dumps(verify(args, manifest, images, tags, files), indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        print('Import failed: ' + str(error), file=sys.stderr)
        sys.exit(1)
