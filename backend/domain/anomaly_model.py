"""Fit a lane-specific isolation forest and record the measured tail score."""
from hashlib import sha256
import json

import numpy as np
from sklearn.ensemble import IsolationForest

from core.errors import DomainError
from domain.reading_metrics import vector


def assess(row,sample):
    if len(sample)<24:
        raise DomainError(409,"Destination receiver lacks 24 healthy reference readings")
    matrix=np.array([vector(item) for item in sample],dtype=float)
    if np.linalg.matrix_rank(matrix-matrix.mean(axis=0))<2:
        raise DomainError(409,"Receiver references do not contain sufficient variation")
    model=IsolationForest(n_estimators=80,random_state=321,contamination=.08,n_jobs=1)
    model.fit(matrix)
    score=float(model.decision_function([vector(row)])[0])
    result={"score":round(score,6),"anomalous":score<0,"reference_count":len(sample),
            "drop_fraction":round(1-row["successes"]/row["polls"],6)}
    history=sorted((item["code"],[round(v,6) for v in vector(item)]) for item in sample)
    return result,sha256(json.dumps(history,sort_keys=True).encode()).hexdigest()