import tempfile
import json
import unittest
import io
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import runner_image as runner


class JoinTests(unittest.TestCase):
    def test_render_parameters(self):
        with patch.object(runner, "join_fragments", return_value="{{color}} dress, {{color}} bow") as load:
            result = runner.evaluate_assignment('@render("/${M}", color=$C)',
                                                {"M": "modc_test", "C": "deep blue"})
            self.assertEqual(load.call_args.args[0], "@join(/modc_test)")
            self.assertEqual(result, "deep blue dress, deep blue bow")
            self.assertEqual(runner.evaluate_assignment('@render(/x, color="red, blue")', {}),
                             "red, blue dress, red, blue bow")
            for args in ("", ", colour=red", ", color=red, color=blue", ', color=""'):
                with self.assertRaises(runner.FlowError):
                    runner.evaluate_assignment(f"@render(/x{args})", {})

    def test_environment_effect_is_local(self):
        raw = "**EFFECT:**\nThe entire subject is ice. The subject's edges glow."
        values = {"raw": raw}
        self.assertEqual(runner.evaluate_assignment("@env_effect($raw)", values),
                         "The entire architecture is ice. The architecture's edges glow.")
        self.assertEqual(runner.evaluate_assignment("@join($raw)", values), raw)
        with self.assertRaises(runner.FlowError):
            runner.evaluate_assignment("@env_effect()", values)

    def test_html_comments_in_flow_and_join_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'prom').mkdir()
            (root / 'prom' / 'note.txt').write_text(
                '<!-- private -->A coat<!-- note -->and a hat.', encoding='utf-8-sig')
            (root / 'detail.txt').write_text(
                'Czech: \u017elu\u0165ou\u010dk\u00fd.<!-- hidden\ncomment -->', encoding='cp1250')
            flow = root / 'flow.txt'
            flow.write_text(
                '<!--\npython unwanted.py\n-->\n'
                '$base = @join(/note, "/note", ./detail.txt)\n'
                'python cli_image.py -p "$base" <!-- ignore $unknown -->\n',
                encoding='utf-8')
            with patch.object(runner, 'ROOT', root), patch.object(runner.subprocess, 'run') as run:
                run.return_value.returncode = 0
                with redirect_stdout(io.StringIO()):
                    runner.execute_nodes(runner.parse_flow(flow), {}, False, flow)
                run.assert_called_once()
                self.assertEqual(run.call_args.args[0], [
                    runner.sys.executable, 'cli_image.py', '-p',
                    'A coat and a hat.\nA coat and a hat.\nCzech: \u017elu\u0165ou\u010dk\u00fd.',
                ])

    def test_html_comments_preserve_line_numbers_and_literal_text(self):
        text = 'one<!-- first\nsecond -->two\n<!-- third -->three'
        result = runner.strip_html_comments(text)
        self.assertEqual(result, 'one \ntwo\n three')
        self.assertEqual(result.count('\n'), text.count('\n'))
        self.assertEqual(runner.strip_html_comments('price $5, [note], <tag>'), 'price $5, [note], <tag>')

    def test_configured_prompt_search_order(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'prom_test').mkdir()
            (root / 'prom_test' / 'dance.txt').write_text('Fallback.', encoding='utf-8')
            config_path = root / 'cli_image.json'
            config_path.write_text(json.dumps({'prompt_file': ['prom', 'prom_test']}), encoding='utf-8')
            with patch.object(runner, 'ROOT', root):
                self.assertEqual(runner.evaluate_assignment('@join(/dance, "text")', {}), 'Fallback.\ntext')
                (root / 'prom').mkdir()
                (root / 'prom' / 'dance.txt').write_text('First.', encoding='utf-8')
                self.assertEqual(runner.evaluate_assignment('@join(/dance)', {}), 'First.')
                (root / 'prom' / 'dance.txt').write_text(' ', encoding='utf-8')
                with self.assertRaisesRegex(runner.FlowError, 'file is empty'):
                    runner.evaluate_assignment('@join(/dance)', {})
                config_path.write_text(json.dumps({'prompt_file': ['prom_test']}), encoding='utf-8')
                self.assertEqual(runner.evaluate_assignment('@join(/dance)', {}), 'Fallback.')

    def test_join_and_command_preserve_prompt_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'first file.txt').write_text('\ufeffA sign reads "HELLO".\n', encoding='utf-8')
            (root / 'second.txt').write_text('A jacket costs $50.\n', encoding='utf-8')
            flow = root / 'example.txt'
            flow.write_text(
                '$file = "first file.txt"\n'
                '$base = @join ("./$file", "second.txt")\n'
                'python cli_image.py -b "$base" -p "A person."\n',
                encoding='utf-8',
            )
            with patch.object(runner, 'ROOT', root), patch.object(runner.subprocess, 'run') as run:
                run.return_value.returncode = 0
                runner.execute_nodes(runner.parse_flow(flow), {}, False, flow)
                args = run.call_args.args[0]
                self.assertEqual(args[3], 'A sign reads "HELLO".\nA jacket costs $50.')
                self.assertEqual(args[5], 'A person.')

    def test_invalid_arguments(self):
        for value in ('@join()', '@join(a,)', '@join(a,,b)', '@join(a b)', '@join a'):
            with self.subTest(value=value), self.assertRaises(runner.FlowError):
                runner.evaluate_assignment(value, {})

    def test_missing_and_empty_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'empty.txt').write_text(' \n', encoding='utf-8')
            with patch.object(runner, 'ROOT', root):
                for name in ('missing.txt', 'empty.txt'):
                    with self.subTest(name=name), self.assertRaises(runner.FlowError):
                        runner.evaluate_assignment(f'@join({name})', {})

    def test_existing_assignment(self):
        self.assertEqual(runner.evaluate_assignment('$first and $second', {'first': 'one', 'second': 'two'}), 'one and two')

    def test_mixed_files_and_text_variables(self):
        variables = {'intro': 'A sign reads "A,B" and costs $5.', 'outfit': 'A linen jacket.'}
        result = runner.evaluate_assignment(
            '@join($intro, "./prom/e_male.txt", "./prom/d_bikni.txt", ${outfit})', variables
        )
        self.assertEqual(result, '\n'.join([
            variables['intro'],
            (runner.ROOT / 'prom/e_male.txt').read_text(encoding='utf-8').strip(),
            (runner.ROOT / 'prom/d_bikni.txt').read_text(encoding='utf-8').strip(),
            variables['outfit'],
        ]))

    def test_short_prompt_with_path_variable_and_literal_text(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'prom').mkdir()
            (root / 'prompts').mkdir()
            (root / 'prom' / 'p_dance.txt').write_text('  Dance movement.\n', encoding='utf-8')
            (root / 'prompts' / 'another.txt').write_text('Another detail.\n', encoding='utf-8')
            with patch.object(runner, 'ROOT', root):
                result = runner.evaluate_assignment(
                    '@join($intro, /p_dance, ./prompts/another.txt, "kresba")',
                    {'intro': 'Opening.'},
                )
            self.assertEqual(result, 'Opening.\nDance movement.\nAnother detail.\nkresba')

    def test_quoted_text_can_contain_comma_and_missing_short_prompt_fails(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(runner, 'ROOT', Path(directory)):
            self.assertEqual(runner.evaluate_assignment('@join("A, B", "kresba")', {}), 'A, B\nkresba')
            with self.assertRaisesRegex(runner.FlowError, 'cannot read @join file'):
                runner.evaluate_assignment('@join(/missing)', {})

    def test_many_arguments_and_reusing_joined_variable(self):
        variables = {'part': 'Text.'}
        result = runner.evaluate_assignment('@join(' + ','.join(['$part'] * 1000) + ')', variables)
        self.assertEqual(result, '\n'.join(['Text.'] * 1000))
        variables['joined'] = result
        self.assertEqual(runner.evaluate_assignment('@join($joined, $part)', variables), result + '\nText.')

    def test_undefined_and_empty_variables(self):
        for variables in ({}, {'intro': '  '}):
            with self.subTest(variables=variables), self.assertRaises(runner.FlowError):
                runner.evaluate_assignment('@join($intro)', variables)


class FilesTests(unittest.TestCase):
    def test_files_in_dir_filters_sorts_and_passes_separate_arguments(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            images = root / 'image folder'
            images.mkdir()
            for name in ('z.JPG', 'a space.png', 'B.jpeg', 'ignore.txt'):
                (images / name).touch()
            (images / 'nested.png').mkdir()
            (images / 'nested.png' / 'hidden.jpg').touch()
            with patch.object(runner, 'ROOT', root):
                files = runner.evaluate_assignment('@files_in_dir("./${folder}")', {'folder': 'image folder'})
            with patch.object(runner.subprocess, 'run') as run:
                run.return_value.returncode = 0
                runner.run_command('python cli_image.py -m --files $refs', {'refs': files}, False, root / 'flow.txt', 1)
            self.assertEqual(run.call_args.args[0][4:], [str(images / name) for name in ('a space.png', 'B.jpeg', 'z.JPG')])

    def test_files_in_dir_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(runner, 'ROOT', Path(directory)):
                for value in ('@files_in_dir()', '@files_in_dir("")', '@files_in_dir(a b)',
                              '@files_in_dir("unterminated)', '@files_in_dir($missing)',
                              '@files_in_dir(missing)', '@files_in_dir(.)'):
                    with self.subTest(value=value), self.assertRaises(runner.FlowError):
                        runner.evaluate_assignment(value, {})

    def test_files_in_loop_preserve_order_and_spaces(self):
        with tempfile.TemporaryDirectory() as directory:
            flow = Path(directory) / 'files.txt'
            flow.write_text(
                '$A = "a space"\n'
                '@for S in 7..8\n'
                '$i1 = "./dest/${A}_bg${S}"\n'
                '$i2 = "./dest/${A}_gr${S}"\n'
                '$f = @files($i1,${i2})\n'
                'python cli_image.py -m --files $f -p "A graphic."\n'
                '@endfor\n', encoding='utf-8',
            )
            with patch.object(runner.subprocess, 'run') as run:
                run.return_value.returncode = 0
                runner.execute_nodes(runner.parse_flow(flow), {}, False, flow)
            self.assertEqual(
                [call.args[0][4:6] for call in run.call_args_list],
                [[f'./dest/a space_bg{s}', f'./dest/a space_gr{s}'] for s in (7, 8)],
            )

    def test_literal_paths_and_quoted_list_variable(self):
        files = runner.evaluate_assignment('@files("a,b.png", "a space.jpg")', {})
        with patch.object(runner.subprocess, 'run') as run:
            run.return_value.returncode = 0
            runner.run_command('python cli_image.py -m --files "$f"', {'f': files}, False, Path('f.txt'), 1)
        self.assertEqual(run.call_args.args[0][4:], ['a,b.png', 'a space.jpg'])

    def test_invalid_files(self):
        for value in ('@files()', '@files(a,)', '@files(a,,b)', '@files(a b)', '@files("")', '@files($missing)'):
            with self.subTest(value=value), self.assertRaises(runner.FlowError):
                runner.evaluate_assignment(value, {})


class PrefixTests(unittest.TestCase):
    def test_prefix_reports_count_and_progress_in_real_and_dry_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'prom').mkdir()
            for name in ('d_b', 'd_a'):
                (root / 'prom' / f'{name}.txt').write_text(name, encoding='utf-8')
            flow = root / 'loop.txt'
            flow.write_text('@for D in @prefix("d_")\npython cli_image.py -p "$D"\n@endfor\n', encoding='utf-8')
            for dry_run in (False, True):
                with self.subTest(dry_run=dry_run):
                    output = io.StringIO()
                    with patch.object(runner, 'ROOT', root), patch.object(runner.subprocess, 'run') as run, redirect_stdout(output):
                        run.return_value.returncode = 0
                        runner.execute_nodes(runner.parse_flow(flow), {}, dry_run, flow)
                    report = output.getvalue()
                    self.assertIn('Loaded 2 matching prompt files.', report)
                    self.assertIn('[for D=d_a 1/2]', report)
                    self.assertIn('[for D=d_b 2/2]', report)
                    self.assertLess(report.index('Loaded 2'), report.index('[for D=d_a'))
                    self.assertEqual(run.call_count, 0 if dry_run else 2)

    def test_prefix_loop_uses_configured_sources_and_join_lookup_order(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('first', 'second'):
                (root / name).mkdir()
            for folder, name, text in (
                ('first', 'd_z.txt', 'Z'), ('first', 'd_a.txt', 'First A'),
                ('second', 'd_a.txt', 'Second A'), ('second', 'd_b.txt', 'B'),
                ('first', 'other.txt', 'Other'), ('first', 'd_ignore.png', 'Ignore'),
            ):
                (root / folder / name).write_text(text, encoding='utf-8')
            (root / 'cli_image.json').write_text(json.dumps(
                {'prompt_file': ['missing', 'first', 'second']}), encoding='utf-8')
            flow = root / 'loop.txt'
            flow.write_text('@for D in @prefix("d_")\n$b = @join("/${D}")\n'
                            'python cli_image.py -b "$b" -n "$D"\n@endfor\n', encoding='utf-8')
            with patch.object(runner, 'ROOT', root), patch.object(runner.subprocess, 'run') as run:
                run.return_value.returncode = 0
                runner.execute_nodes(runner.parse_flow(flow), {}, False, flow)
            self.assertEqual([call.args[0][3:] for call in run.call_args_list],
                             [['First A', '-n', 'd_a'], ['B', '-n', 'd_b'], ['Z', '-n', 'd_z']])

    def test_defaults_legacy_config_and_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'prom').mkdir()
            (root / 'prom' / 'd_a.txt').write_text('A', encoding='utf-8')
            with patch.object(runner, 'ROOT', root):
                self.assertEqual(runner.parse_for_values('@prefix("d_")', Path('f.txt'), 2), ['d_a'])
                (root / 'cli_image.json').write_text('{"prompt_file":"prom/prompt.txt"}', encoding='utf-8')
                self.assertEqual(runner.parse_for_values("@prefix('d_')", Path('f.txt'), 2), ['d_a'])
                for spec in ('@prefix()', '@prefix(d_)', '@prefix("d_", "a_")', '@prefix("none_")'):
                    with self.subTest(spec=spec), self.assertRaisesRegex(runner.FlowError, 'f.txt:2:'):
                        runner.parse_for_values(spec, Path('f.txt'), 2)


class RandomAssignmentTests(unittest.TestCase):
    def test_random_image_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            images = root / 'art, objects'
            images.mkdir()
            expr = '@random in @files_in_dir("./$folder")'
            variables = {'folder': images.name}
            with patch.object(runner, 'ROOT', root):
                (images / 'notes.txt').touch()
                with self.assertRaisesRegex(runner.FlowError, 'no PNG'):
                    runner.evaluate_assignment(expr, variables)
                paths = [str(images / name) for name in ('a.JPG', 'b space.png')]
                for path in paths:
                    Path(path).touch()
                with patch.object(runner.random, 'choice', side_effect=lambda items: items[-1]) as pick:
                    img = runner.evaluate_assignment(expr, variables)
                    pick.assert_called_once_with(paths)
                self.assertEqual(img, paths[-1])
                self.assertEqual(runner.evaluate_assignment('@files($img)', {'img': img}), [img])
                with patch.object(runner.subprocess, 'run') as run:
                    run.return_value.returncode = 0
                    runner.run_command('python cli_image.py -e $img', {'img': img}, False, root / 'flow.txt', 1)
                    self.assertEqual(run.call_args.args[0][2:], ['-e', img])

    def test_value_sources_and_variables_preserve_commas(self):
        for spec, variables, expected in (
            ('d_dress,d_other', {}, ['d_dress', 'd_other']),
            ('10..20 step 5', {}, ['10', '15', '20']),
            ('$a,${b}', {'a': 'A, B', 'b': 'C'}, ['A, B', 'C']),
            ('d_only', {}, ['d_only']),
        ):
            with self.subTest(spec=spec), patch.object(runner.random, 'choice', side_effect=lambda values: values[-1]) as choice:
                self.assertEqual(runner.evaluate_assignment('@random in ' + spec, variables), expected[-1])
                choice.assert_called_once_with(expected)

    def test_prefix_is_selected_again_each_iteration_and_can_be_joined(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'prom').mkdir()
            for name in ('d_a', 'd_b'):
                (root / 'prom' / f'{name}.txt').write_text(name + ' text', encoding='utf-8')
            flow = root / 'random.txt'
            flow.write_text(
                '@for T in 10,15\n'
                '$D = @random in @prefix("d_")\n'
                '$dress = @join("/${D}")\n'
                'python cli_image.py -p "$dress" -t $T\n@endfor\n', encoding='utf-8')
            with patch.object(runner, 'ROOT', root), patch.object(runner.random, 'choice', side_effect=['d_b', 'd_a']) as choice, patch.object(runner.subprocess, 'run') as run:
                run.return_value.returncode = 0
                nodes = runner.parse_flow(flow)
                choice.assert_not_called()
                runner.execute_nodes(nodes, {}, False, flow)
            self.assertEqual(choice.call_count, 2)
            self.assertEqual([call.args[0][3:] for call in run.call_args_list],
                             [['d_b text', '-t', '10'], ['d_a text', '-t', '15']])

    def test_invalid_source_reports_assignment_location(self):
        for value in ('@random', '@random in ', '@random in a,,b',
                      '@random in 1..3 step 0', '@random in $missing', '@random in @prefix()'):
            with self.subTest(value=value), self.assertRaisesRegex(runner.FlowError, 'random.txt:7:'):
                runner.execute_nodes([runner.Assignment(7, 'D', value)], {}, True, Path('random.txt'))


class LoopVariableTests(unittest.TestCase):
    def test_full_prompts_and_duplicates(self):
        with tempfile.TemporaryDirectory() as directory:
            flow = Path(directory) / 'loop.txt'
            flow.write_text(
                '$intro = A photograph, with soft light.\n'
                '$base1 = @join($intro, "./prom/e_male.txt")\n'
                '$base3 = A sign reads "HELLO", beside a door.\n'
                '@for B in $base1, ${base3}, $base3\n'
                'python cli_image.py -b "$B" -p "A person."\n'
                '@endfor\n', encoding='utf-8',
            )
            variables = {}
            with patch.object(runner.subprocess, 'run') as run:
                run.return_value.returncode = 0
                runner.execute_nodes(runner.parse_flow(flow), variables, False, flow)
                self.assertEqual([call.args[0][3] for call in run.call_args_list],
                                 [variables['base1'], variables['base3'], variables['base3']])
                self.assertNotIn('B', variables)

    def test_missing_variable_reports_location(self):
        block = runner.ForBlock(12, 'B', ['$missing'], [])
        with self.assertRaisesRegex(runner.FlowError, r'loop.txt:12: undefined variable: \$missing'):
            runner.execute_nodes([block], {}, False, Path('loop.txt'))

    def test_nested_loop_and_numeric_range(self):
        path = Path('loop.txt')
        inner = runner.ForBlock(2, 'B', ['$A'], [runner.Command(3, 'python cli_image.py -s $B')])
        outer = runner.ForBlock(1, 'A', runner.parse_for_values('10..20 step 10', path, 1), [inner])
        with patch.object(runner.subprocess, 'run') as run:
            run.return_value.returncode = 0
            runner.execute_nodes([outer], {}, False, path)
            self.assertEqual([call.args[0][3] for call in run.call_args_list], ['10', '20'])


if __name__ == '__main__':
    unittest.main()
