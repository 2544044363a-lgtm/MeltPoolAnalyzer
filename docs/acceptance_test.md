# Acceptance Test Notes

## Local Developer Test

```powershell
python -m pytest tests -v
python main.py --no-ui
```

## Industrial Acceptance Direction

- 8 hour continuous run
- no crash, no deadlock, no data loss
- GPU display mode >= 20 FPS when deployment hardware is available
- width/height standard sample error <= 5%
- center position error <= 3 px
- deviation error <= 0.10 mm where optical resolution supports it

