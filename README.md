
# Momentum Rotation Strategy (v2.21)

Refactored momentum rotation strategy with modular architecture.

## Directory Structure
- `config/`: Configuration parameters
- `data/`: Data loading and processing
- `strategy/`: Core strategy logic (Momentum, Vol Target, Regime Filter)
- `backtest/`: Backtest execution engine
- `utils/`: Metrics, visualization, IO
- `results/`: Output results

## How to Run
1. Ensure data is in the configured data directory (default: `dataset/`).
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run main script:
   ```bash
   python main.py
   ```

## Configuration
Modify `config/basic_config.py` for data paths and `config/strategy_config.py` for strategy parameters.
