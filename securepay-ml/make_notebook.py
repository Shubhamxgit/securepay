"""Regenerate the self-contained Colab notebook after editing source files."""
import json
from pathlib import Path
root = Path(__file__).resolve().parent
cells = []
def md(s):
    cells.append(dict(cell_type="markdown", metadata={}, source=s.splitlines(True)))
def code(s):
    cells.append(dict(cell_type="code", metadata={}, execution_count=None, outputs=[], source=s.splitlines(True)))

md("""# SecurePay fraud detection
Train and evaluate chronological, customer-aware models on synthetic benchmarks. Run the cells in order. CPU supports the tabular experiments. Optional neural experiments use CUDA when available.

The notebook embeds the project source. Results and models are saved to the configured workspace. The final test period is reserved for frozen candidates.""")
code("""from pathlib import Path
import os, sys, subprocess, json
IN_COLAB = 'google.colab' in sys.modules
USE_DRIVE = IN_COLAB  # Set False for an ephemeral session.
if USE_DRIVE:
    from google.colab import drive
    drive.mount('/content/drive')
ROOT = Path('/content/drive/MyDrive/SecurePay') if USE_DRIVE else Path.cwd() / 'securepay-work'
ROOT.mkdir(parents=True, exist_ok=True)
os.chdir(ROOT)
print(ROOT)""")
md("## Install and restore the project\nThe embedded files are refreshed on each run. Existing datasets, checkpoints and results are retained.")
files = ["requirements.txt"] + [str(p.relative_to(root)).replace("\\", "/") for p in sorted((root/"src").glob("*.py"))]
files += [str(p.relative_to(root).as_posix()) for p in sorted((root/"tests").glob("*.py"))]
payload = {name:(root/name).read_text(encoding="utf-8") for name in files}
code("SOURCE = " + repr(payload) + """
for name, content in SOURCE.items():
    p = Path(name)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding='utf-8')
for name in ['data', 'models', 'results']:
    Path(name).mkdir(exist_ok=True)
subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', '-r', 'requirements.txt'])""")
md("""## Obtain the data
The Handbook archive is downloaded from the identified repository and checked against the audited SHA-256. Its numeric pickle literals are parsed without executing pickle instructions. To use an independently reviewed CSV, upload it and set HAND_PATH. BankSim is obtained through the authorized Kaggle download and uploaded separately.""")
code("""from src.data_loader import download_handbook
HAND_PATH = Path('data/handbook.zip')
if not HAND_PATH.exists():
    download_handbook(HAND_PATH)
BANK_PATH = Path('data/bank.zip')
RUN_BANKSIM = False
if RUN_BANKSIM and not BANK_PATH.exists():
    from google.colab import files
    uploaded = files.upload()
    BANK_PATH.write_bytes(next(iter(uploaded.values())))""")
md("""## Verify history construction
All rows at the same timestamp see the same earlier history. The warm-up period contributes history and is excluded from training. BankSim uses daily steps and has no intraday features.""")
code("""def run(*args):
    subprocess.check_call([sys.executable, '-u', *map(str, args)])
run('-m', 'unittest', 'discover', '-s', 'tests', '-v') if Path('tests').exists() else None
run('-c', "import sys; sys.path.insert(0,'src'); from behaviour_features import History; h=History(); h.update(0,100,'a',None); print(h.snapshot(60,'b',None))")""")
md("""## Train the core comparison
Experiment A uses transaction fields, B adds individual history and C adds recipient context. Logistic regression, random forest, XGBoost and isolation forest share frozen chronological periods. The policy budget is 10 alerts per 1,000 transactions. Cached experiments are reused when data and code hashes match.""")
code("""def experiment(dataset, path, models='logistic,forest,xgboost,isolation', imbalance='original,weights'):
    run('src/train.py', '--dataset', dataset, '--data', path, '--models', models,
        '--imbalance', imbalance, '--output', f'results/{dataset}',
        '--cache', 'models/experiments', '--feature-cache', f'data/{dataset}-features.joblib')
experiment('handbook', HAND_PATH)""")
md("""## Compare imbalance methods
Resampling occurs only on training feature vectors. SMOTE and SMOTENC do not generate customer IDs or sequences. Synthetic vectors can violate behavioural relationships, so interpret their results cautiously. This cell is optional because it can be expensive.""")
code("""RUN_RESAMPLING = False
if RUN_RESAMPLING:
    run('src/train.py', '--dataset', 'handbook', '--data', HAND_PATH,
        '--models', 'logistic,xgboost', '--imbalance', 'original,weights,ros,smote,smotenc',
        '--output', 'results/imbalance', '--cache', 'models/experiments',
        '--feature-cache', 'data/handbook-features.joblib', '--no-export')""")
md("## Additional models\nLightGBM and the XGBoost plus Isolation Forest hybrid use the same splits. Each command can resume from completed model files.")
code("""RUN_EXTRA = False
if RUN_EXTRA:
    run('src/train.py', '--dataset', 'handbook', '--data', HAND_PATH,
        '--models', 'lightgbm,hybrid', '--imbalance', 'original,weights',
        '--output', 'results/extra', '--cache', 'models/experiments',
        '--feature-cache', 'data/handbook-features.joblib', '--no-export')""")
md("""## Neural experiments
Dense and autoencoder models use tabular inputs. LSTM, GRU and temporal CNN use actual earlier events from the same customer, with padding, masks and time gaps. CNN-LSTM is available for a follow-up comparison. Each epoch saves a resumable checkpoint. Autoencoder errors remain a ranking score.""")
code("""RUN_NEURAL = False
if RUN_NEURAL:
    run('-m', 'pip', 'install', '-q', 'torch')
    for kind in ['dense', 'autoencoder', 'lstm', 'gru', 'cnn']:
        for length in ([10, 30] if kind in ['lstm', 'gru', 'cnn'] else [10]):
            run('src/neural.py', '--cache', 'data/handbook-features.joblib', '--dataset', 'handbook',
                '--kind', kind, '--length', length, '--output', f'results/neural/{kind}-{length}.json')""")
md("## Independent BankSim comparison\nUpload the Kaggle archive or its CSV first. The fixed BankSim split uses daily steps and excludes time-of-day signals.")
code("""if RUN_BANKSIM:
    experiment('banksim', BANK_PATH)
    run('src/report.py', '--results', 'results/banksim')""")
md("""## Separate phishing experiment
The optional UCI PhiUSIIL URL dataset is credited to Prasad and Chandra. Upload its archive to data/phiusiil.zip. The experiment uses URL text only and never visits a URL. QR image training requires a separate labelled image dataset.""")
code("""RUN_PHISHING = False
if RUN_PHISHING:
    run('src/phishing.py', '--mode', 'url', '--phiusiil', '--data', 'data/phiusiil.zip',
        '--output', 'results/phishing-url.json')
    import shutil
    shutil.copy2('results/phishing-url.joblib', 'models/phishing-url.joblib')""")
md("## Inspect results and export\nThe metrics file contains the final frozen evaluation. Probability estimates are enabled only when the independent policy-period calibration check passes. A benchmark estimate is not a validated wallet fraud probability.")
code("""import pandas as pd
candidate_results = ['results/handbook']
if RUN_RESAMPLING:
    candidate_results.append('results/imbalance')
if RUN_EXTRA:
    candidate_results.append('results/extra')
run('src/select_candidate.py', '--results', *candidate_results, '--cache', 'models/experiments',
    '--models', 'models', '--output', 'results/selection.json')
run('src/finalize.py', '--cache', 'data/handbook-features.joblib',
    '--models', 'models', '--results', 'results/handbook')
run('src/export_metadata.py', '--models', 'models')
run('src/report.py', '--results', 'results/handbook')
run('src/research_summary.py', '--results', 'results')
display(pd.read_csv('results/handbook/leaderboard.csv').sort_values('recall', ascending=False).head(20))
print(Path('results/handbook/metrics.json').read_text())
import shutil
archive = shutil.make_archive(str(ROOT/'securepay-export'), 'zip', root_dir=ROOT,
    base_dir='results')
print('Results archive:', archive)
if Path('models/selected.joblib').exists():
    from zipfile import ZipFile
    with ZipFile(ROOT/'securepay-model.zip', 'w') as z:
        for name in ['selected.joblib', 'feature-schema.json', 'calibrator.joblib',
                     'preprocessing.joblib', 'preprocessing.json', 'model-version.txt']:
            z.write(Path('models')/name, name)
        if Path('models/phishing-url.joblib').exists():
            z.write('models/phishing-url.joblib', 'phishing-url.joblib')
    print('Model archive:', ROOT/'securepay-model.zip')
if IN_COLAB:
    from google.colab import files
    files.download(str(ROOT/'securepay-export.zip'))
    if (ROOT/'securepay-model.zip').exists():
        files.download(str(ROOT/'securepay-model.zip'))""")
notebook = dict(nbformat=4, nbformat_minor=5, metadata=dict(
    kernelspec=dict(display_name="Python 3", language="python", name="python3"),
    language_info=dict(name="python")), cells=cells)
for i, cell in enumerate(cells):
    cell["id"] = f"securepay-{i:03d}"
(root/"SecurePay_Fraud_Detection.ipynb").write_text(json.dumps(notebook, indent=1), encoding="utf-8")
