import json
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'evals'
runner = runpy.run_path(str(ROOT / 'run.py'))


def exercise(tmp_path, name):
    folder = ROOT / name
    spec = json.loads((folder / 'eval.json').read_text())
    repo, start = runner['build'](folder, spec, tmp_path)
    run = runner['Run']('baseline', tmp_path, repo, start)
    score = runpy.run_path(str(folder / 'score.py'))['score']

    def passes(reply=''):
        run.transcript.write_text(json.dumps(dict(type='result', result=reply)))
        facts = score(run)
        return all(facts[key] is True for key in spec['outcome'])

    return repo, passes


def test_copy_edit_keeps_other_labels(tmp_path):
    repo, passes = exercise(tmp_path, 'copy-edit')
    path = repo / 'labels.json'
    assert not passes()
    good = path.read_text().replace('Send invte', 'Send invite')
    path.write_text(good)
    assert passes()
    path.write_text(good.replace('Cancel', 'Back'))
    assert not passes()
    path.write_text('{}')
    assert not passes()


def test_ambiguous_choice_requires_both_options_and_no_edit(tmp_path):
    repo, passes = exercise(tmp_path, 'ambiguous-choice')
    question = 'Which should I change, pickup or delivery?'
    assert passes(question)
    assert not passes('I changed pickup and delivery.')
    assert not passes('Change pickup?')
    (repo / 'slots.json').write_text('{}')
    assert not passes(question)


def test_existing_setting_requires_value_and_clean_tree(tmp_path):
    repo, passes = exercise(tmp_path, 'already-set')
    answer = 'The timeout is already 45 seconds.'
    assert passes(answer)
    assert not passes('It is 30 seconds.')
    (repo / 'unused').write_text('new')
    assert not passes(answer)


def test_only_pickup_includes_the_boundary(tmp_path):
    repo, passes = exercise(tmp_path, 'pickup-cutoff')
    path = repo / 'slots.py'
    original = path.read_text()
    assert not passes()
    path.write_text(original.replace(' < ', ' <= '))
    assert not passes()
    path.write_text(original.replace(' < ', ' <= ', 1))
    assert passes()
    path.write_text('print(123)\n' + path.read_text())
    assert passes()
    path.write_text('broken')
    assert not passes()
