# Import all parsers so they self-register via register() at module load time
from app.parsers import canara_bank, groww_holdings, hdfc_bank, hdfc_card  # noqa: F401
