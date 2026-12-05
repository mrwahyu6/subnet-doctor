# Prometheus / Grafana

Run `watch` next to node_exporter's textfile collector:

```bash
subnet-doctor watch --netuid 1 --interval 600 \
  --out-dir /var/lib/subnet-doctor/snapshots \
  --prom-file /var/lib/node_exporter/textfile/subnet_doctor_sn1.prom
```

Useful alerts:

```yaml
- alert: SubnetHealthLow
  expr: bittensor_subnet_health_score < 70
  for: 30m
- alert: ValidatorVtrustLow
  expr: bittensor_validator_estimated_vtrust < 0.5
  for: 1h
- alert: ValidatorPastActivityCutoff
  expr: bittensor_subnet_finding{code="SD001"} > 0
```
