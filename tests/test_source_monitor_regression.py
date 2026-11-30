"""Regression scenarios beyond statement and branch coverage."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from source_monitor import SourceMonitor


class SourceMonitorRegressionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.now = 0
        self.monitor = SourceMonitor(
            self.root, directories={'pkg': '.py', 'webserver': ('.js', '.css', '.html')},
            extra_files='settings.ini', clock=lambda: self.now,
        )

    def write(self, name, value='initial'):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding='utf-8')
        return path

    def poll(self, now):
        self.now = now
        return self.monitor.poll()

    def test_nested_scan_failure_retains_complete_baseline(self):
        self.write('main.py')
        self.write('pkg/sub/old.py')
        self.assertEqual(self.poll(0), ())
        self.write('main.py', 'changed content')
        self.assertEqual(self.poll(5), ())
        real_scandir = os.scandir

        def scan(path):
            if Path(path) == self.root / 'pkg/sub':
                raise FileNotFoundError('directory vanished during scan')
            return real_scandir(path)

        with patch('source_monitor.monitor.os.scandir', side_effect=scan):
            with self.assertRaises(FileNotFoundError):
                self.poll(10)
        self.write('pkg/sub/new.py')
        self.assertEqual(self.poll(15), ())
        self.assertEqual(self.poll(20), ())
        self.assertEqual(self.poll(25), ('main.py', 'pkg/sub/new.py'))
        self.assertEqual(self.poll(30), ())

    def test_stat_race_does_not_report_partial_snapshot(self):
        self.write('main.py')
        self.write('second.py')
        self.assertEqual(self.poll(0), ())
        self.write('main.py', 'changed content')
        real_scandir = os.scandir

        class VanishedEntry:
            name = 'second.py'

            def is_dir(self, *, follow_symlinks):
                return False

            def is_file(self, *, follow_symlinks):
                return True

            def stat(self, *, follow_symlinks):
                raise FileNotFoundError('file vanished before stat')

        # Use real entries for the rest of the directory and inject failure
        # after the changed file has already been inspected.
        from contextlib import contextmanager

        @contextmanager
        def scan(path):
            with real_scandir(path) as entries:
                yield [entry for entry in entries if entry.name != 'second.py'] + [VanishedEntry()]

        with patch('source_monitor.monitor.os.scandir', side_effect=scan):
            with self.assertRaises(FileNotFoundError):
                self.poll(5)
        (self.root / 'second.py').unlink()
        self.assertEqual(self.poll(10), ())
        self.assertEqual(self.poll(20), ('main.py', 'second.py'))

    def test_large_tree_reports_only_changed_paths(self):
        for number in range(500):
            self.write(f'pkg/group{number // 25:02}/module{number:03}.py')
            self.write(f'webserver/node_modules/group{number // 25:02}/file{number:03}.js')
        self.assertEqual(self.poll(0), ())
        self.write('pkg/group00/module001.py', 'updated content')
        (self.root / 'pkg/group19/module499.py').unlink()
        self.write('pkg/group20/new.py')
        self.write('webserver/node_modules/group00/file000.js', 'ignored update')
        self.assertEqual(self.poll(5), ())
        self.assertEqual(self.poll(15), ('pkg/group00/module001.py', 'pkg/group19/module499.py',
                                         'pkg/group20/new.py'))
        self.assertEqual(self.poll(20), ())

    def test_repeated_atomic_replacements_restart_settle_window(self):
        original = self.write('main.py', 'aaaa')
        self.assertEqual(self.poll(0), ())
        for now, value in ((5, 'bbbb'), (10, 'cccc'), (15, 'dddd')):
            before = original.stat()
            replacement = self.write('.temporary', value)
            os.utime(replacement, ns=(before.st_atime_ns, before.st_mtime_ns))
            replacement.replace(original)
            self.assertEqual(self.poll(now), ())
        self.assertEqual(self.poll(20), ())
        self.assertEqual(self.poll(25), ('main.py',))
        self.assertEqual(self.poll(30), ())

    def test_nested_symlink_and_fifo_are_ignored(self):
        self.write('pkg/main.py')
        outside = self.write('outside/target.py')
        self.assertEqual(self.poll(0), ())
        (self.root / 'pkg/link.py').symlink_to(outside)
        (self.root / 'pkg/linked').symlink_to(outside.parent, target_is_directory=True)
        (self.root / 'pkg/cycle').symlink_to(self.root / 'pkg', target_is_directory=True)
        os.mkfifo(self.root / 'pkg/pipe.py')
        outside.write_text('changed', encoding='utf-8')
        self.assertEqual(self.poll(5), ())
        self.assertEqual(self.poll(15), ())

    def test_relative_root_remains_bound_after_working_directory_change(self):
        previous = Path.cwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(self.root)
        self.write('main.py')
        self.monitor = SourceMonitor('.', clock=lambda: self.now)
        self.assertEqual(self.poll(0), ())
        other = self.root / 'other'
        other.mkdir()
        os.chdir(other)
        self.write('other/main.py', 'ignored')
        self.assertEqual(self.poll(5), ())
        self.write('main.py', 'changed content')
        self.assertEqual(self.poll(10), ())
        self.assertEqual(self.poll(20), ('main.py',))

    def test_same_size_in_place_edit_with_explicit_timestamp(self):
        path = self.write('main.py', 'initial')
        before = path.stat()
        self.assertEqual(self.poll(0), ())
        path.write_text('changed', encoding='utf-8')
        # The simulated poll clock does not advance filesystem timestamps.
        # Set a distinct timestamp instead of relying on the runner's clock.
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns - 2_000_000_000))
        after = path.stat()
        self.assertEqual(after.st_size, before.st_size)
        self.assertEqual(after.st_ino, before.st_ino)
        self.assertNotEqual(after.st_mtime_ns, before.st_mtime_ns)
        self.assertEqual(self.poll(5), ())
        self.assertEqual(self.poll(15), ('main.py',))
        self.assertEqual(self.poll(20), ())

    def test_metadata_only_change_is_reported(self):
        path = self.write('main.py')
        self.assertEqual(self.poll(0), ())
        before = path.stat()
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns - 2_000_000_000))
        self.assertEqual(self.poll(5), ())
        self.assertEqual(self.poll(15), ('main.py',))
        self.assertEqual(path.read_text(encoding='utf-8'), 'initial')

    def test_independent_monitors_do_not_share_state(self):
        self.write('main.py')
        other = SourceMonitor(self.root, root_suffixes=(), extra_files='settings.ini',
                              settle_time=0, clock=lambda: self.now)
        self.assertEqual(self.poll(0), ())
        self.assertEqual(other.poll(), ())
        self.write('main.py', 'changed content')
        self.write('settings.ini')
        self.assertEqual(self.poll(5), ())
        self.assertEqual(other.poll(), ('settings.ini',))
        self.assertEqual(self.poll(15), ('main.py', 'settings.ini'))
        self.assertEqual(other.poll(), ())
