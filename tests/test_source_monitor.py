"""Deterministic source-monitor tests using real temporary project trees."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from source_monitor import SourceMonitor


class SourceMonitorTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.now = 0
        self.monitor = SourceMonitor(
            self.root, directories={"pkg": (".py",), "webserver": (".js", ".html", ".css")},
            extra_files=("app.ini",), exclude_names=("private.py",), clock=lambda: self.now,
        )

    def write(self, name, value="initial"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")
        return path

    def poll(self, now):
        self.now = now
        return self.monitor.poll()

    def test_baseline_and_throttle(self):
        self.write("main.py")
        self.assertEqual(self.poll(0), ())
        with patch.object(self.monitor, "_snapshot", wraps=self.monitor._snapshot) as scan:
            self.assertEqual(self.poll(4.99), ())
            scan.assert_not_called()
            self.assertEqual(self.poll(5), ())
            scan.assert_called_once()

    def test_multiple_changes_reset_settling_and_emit_once(self):
        self.write("main.py")
        self.write("pkg/old.py")
        self.assertEqual(self.poll(0), ())
        self.write("main.py", "modified")
        self.assertEqual(self.poll(5), ())
        (self.root / "pkg/old.py").rename(self.root / "pkg/new.py")
        self.write("pkg/nested/added.py")
        self.assertEqual(self.poll(10), ())
        self.assertEqual(self.poll(15), ())
        self.assertEqual(self.poll(20), ("main.py", "pkg/nested/added.py", "pkg/new.py", "pkg/old.py"))
        self.assertEqual(self.poll(25), ())
        self.write("app.ini")
        self.assertEqual(self.poll(30), ())
        self.assertEqual(self.poll(40), ("app.ini",))

    def test_scope_and_ignored_entries(self):
        self.assertEqual(self.poll(0), ())
        for name in ("other/x.py", "tests/test_x.py", "benchmarks/x.py", "documentation/x.py",
                     ".hidden.py", "private.py", "pkg/private.py", "pkg/__pycache__/x.py",
                     "webserver/node_modules/x.js", "webserver/.hidden/x.js", "pkg/data.txt",
                     "webserver/generated.png", "other.ini", "main.pyc"):
            self.write(name)
        self.write("webserver/frame.js")
        self.write("webserver/page.html")
        self.write("webserver/nested/frame.css")
        self.assertEqual(self.poll(5), ())
        self.assertEqual(self.poll(15), ("webserver/frame.js", "webserver/nested/frame.css", "webserver/page.html"))

    def test_symlinks_not_followed(self):
        target = self.write("other/target.py")
        (self.root / "linked.py").symlink_to(target)
        (self.root / "pkg").symlink_to(target.parent, target_is_directory=True)
        self.assertEqual(self.poll(0), ())
        target.write_text("changed", encoding="utf-8")
        self.assertEqual(self.poll(5), ())
        self.assertEqual(self.poll(15), ())

    def test_replacement_with_preserved_mtime_and_size(self):
        source = self.write("main.py", "abc")
        before = source.stat()
        self.assertEqual(self.poll(0), ())
        replacement = self.write("temporary", "xyz")
        os.utime(replacement, ns=(before.st_atime_ns, before.st_mtime_ns))
        replacement.replace(source)
        self.assertEqual(self.poll(5), ())
        self.assertEqual(self.poll(15), ("main.py",))

    def test_transient_file_disappears_before_settled(self):
        self.assertEqual(self.poll(0), ())
        transient = self.write("new.py")
        self.assertEqual(self.poll(5), ())
        transient.unlink()
        self.assertEqual(self.poll(10), ())
        self.assertEqual(self.poll(20), ())

    def test_scan_error_discards_candidate_and_retries(self):
        self.write("main.py")
        self.assertEqual(self.poll(0), ())
        self.write("main.py", "changed content")
        self.assertEqual(self.poll(5), ())
        with patch("source_monitor.monitor.os.scandir", side_effect=PermissionError("denied")):
            with self.assertRaises(PermissionError):
                self.poll(10)
        self.assertEqual(self.poll(15), ())
        self.assertEqual(self.poll(20), ())
        self.assertEqual(self.poll(25), ("main.py",))

    def test_missing_root_at_startup_and_recovery(self):
        self.monitor = SourceMonitor(self.root / "missing", clock=lambda: self.now)
        with self.assertRaises(FileNotFoundError):
            self.poll(0)
        self.write("missing/main.py")
        self.assertEqual(self.poll(5), ())
        self.assertEqual(self.poll(15), ())

    def test_directory_removal_and_recreation(self):
        self.write("pkg/nested/one.py")
        self.assertEqual(self.poll(0), ())
        (self.root / "pkg/nested/one.py").unlink()
        (self.root / "pkg/nested").rmdir()
        (self.root / "pkg").rmdir()
        self.assertEqual(self.poll(5), ())
        self.assertEqual(self.poll(15), ("pkg/nested/one.py",))
        self.write("pkg/two.py")
        self.assertEqual(self.poll(20), ())
        self.assertEqual(self.poll(30), ("pkg/two.py",))

    def test_zero_settle_and_default_directory_scope(self):
        self.monitor = SourceMonitor(self.root, settle_time=0, clock=lambda: self.now)
        self.assertEqual(self.poll(0), ())
        self.write("pkg/ignored.py")
        self.write("main.py")
        self.assertEqual(self.poll(5), ("main.py",))
        self.assertEqual(self.poll(10), ())

    def test_invalid_intervals(self):
        for interval, settle in ((0, 10), (-1, 10), (5, -1)):
            with self.subTest(interval=interval, settle=settle):
                with self.assertRaises(ValueError):
                    SourceMonitor(self.root, check_interval=interval, settle_time=settle)

    def test_invalid_nonfinite_intervals_and_clock(self):
        for value in (float('nan'), float('inf'), -float('inf')):
            for option in ('check_interval', 'settle_time'):
                with self.subTest(value=value, option=option):
                    with self.assertRaises(ValueError):
                        SourceMonitor(self.root, **{option: value})
        with self.assertRaises(TypeError):
            SourceMonitor(self.root, clock=None)

    def test_literal_names_and_suffix_validation(self):
        for name in ('', '.', '..', 'pkg/sub', 'pkg\\sub', 'bad\x00name', 123):
            for option in ('extra_files', 'exclude_names', 'directories'):
                with self.subTest(name=name, option=option):
                    value = {name: '.py'} if option == 'directories' else (name,)
                    with self.assertRaises(ValueError):
                        SourceMonitor(self.root, **{option: value})
        for suffix in ('py', '', '.', 'pkg/sub', 123):
            for option in ('root_suffixes', 'directories'):
                with self.subTest(suffix=suffix, option=option):
                    value = {'pkg': (suffix,)} if option == 'directories' else (suffix,)
                    with self.assertRaises(ValueError):
                        SourceMonitor(self.root, **{option: value})

    def test_explicit_root_files_and_single_string_options(self):
        self.monitor = SourceMonitor(
            self.root, root_suffixes=(), directories={'pkg': '.py'},
            extra_files='main.py', exclude_names='private.py',
            settle_time=0, clock=lambda: self.now,
        )
        self.assertEqual(self.poll(0), ())
        for name in ('main.py', 'other.py', 'pkg/main.py', 'pkg/private.py'):
            self.write(name)
        self.assertEqual(self.poll(5), ('main.py', 'pkg/main.py'))
        self.monitor = SourceMonitor(self.root, root_suffixes='.ini',
                                     settle_time=0, clock=lambda: self.now)
        self.assertEqual(self.poll(10), ())
        self.write('settings.ini')
        self.write('another.py')
        self.assertEqual(self.poll(15), ('settings.ini',))

    def test_configuration_copies_mutable_inputs(self):
        suffixes = ['.py']
        directories = {'pkg': suffixes}
        extras = ['app.ini']
        self.monitor = SourceMonitor(self.root, directories=directories,
                                     extra_files=extras, settle_time=0,
                                     clock=lambda: self.now)
        self.assertEqual(self.poll(0), ())
        suffixes.append('.txt')
        directories['other'] = ['.py']
        extras.append('other.ini')
        for name in ('pkg/main.py', 'pkg/file.txt', 'other/main.py', 'app.ini', 'other.ini'):
            self.write(name)
        self.assertEqual(self.poll(5), ('app.ini', 'pkg/main.py'))
