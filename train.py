import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import MinMaxScaler
import pickle

df = pd.read_csv("dataset.csv")

X = df.drop("dropout", axis=1)
y = df["dropout"]

# ✅ SCALE FEATURES
scaler = MinMaxScaler()
X_scaled = scaler.fit_transform(X)

# ✅ BETTER MODEL
model = RandomForestClassifier(n_estimators=200, random_state=42)

model.fit(X_scaled, y)

# SAVE MODEL + SCALER
pickle.dump(model, open("model.pkl", "wb"))
pickle.dump(scaler, open("scaler.pkl", "wb"))

print("Model retrained successfully")