import torch
import torch.nn as nn
import torch.optim as optim
import numpy as np
import os

# Set random seed for reproducibility
torch.manual_seed(42)
np.random.seed(42)

# Generate synthetic dataset for NNDL project
# Features: [Category (0-5), Temperature (C), Humidity (%), Days to Expiry]
# Target: Risk Score (0-100)
print("Generating synthetic dataset...")
num_samples = 2000
categories = np.random.randint(0, 6, size=(num_samples, 1))
temperatures = np.random.uniform(2.0, 30.0, size=(num_samples, 1))
humidities = np.random.uniform(30.0, 90.0, size=(num_samples, 1))
days_to_expiry = np.random.uniform(0.0, 100.0, size=(num_samples, 1))

# Formula for dummy risk: higher temp/humidity and lower days to expiry = higher risk
# Category 0-2 (e.g., dairy, meat) are more sensitive
sensitivity = np.where(categories <= 2, 1.5, 0.8)

risk = (temperatures / 30.0 * 40.0 * sensitivity) + \
       (humidities / 90.0 * 20.0 * sensitivity) + \
       ((100 - days_to_expiry) / 100 * 40.0)

# Add some noise to make it realistic
risk += np.random.normal(0, 5, size=(num_samples, 1))
risk = np.clip(risk, 0.0, 100.0)

# Normalize inputs for the Neural Network
X = np.hstack([categories / 5.0, temperatures / 30.0, humidities / 100.0, days_to_expiry / 100.0])
y = risk / 100.0  # Scale target to 0-1 for Sigmoid output layer

X_tensor = torch.FloatTensor(X)
y_tensor = torch.FloatTensor(y)

# Define Multilayer Perceptron (MLP) Model
class SpoilageRiskModel(nn.Module):
    def __init__(self):
        super(SpoilageRiskModel, self).__init__()
        self.layers = nn.Sequential(
            nn.Linear(4, 16),
            nn.ReLU(),
            nn.Linear(16, 8),
            nn.ReLU(),
            nn.Linear(8, 1),
            nn.Sigmoid()  # Output layer bounds result between 0 and 1
        )

    def forward(self, x):
        return self.layers(x)

model = SpoilageRiskModel()
criterion = nn.MSELoss()
optimizer = optim.Adam(model.parameters(), lr=0.01)

print("Starting training of NNDL model...")
epochs = 500
for epoch in range(epochs):
    optimizer.zero_grad()
    outputs = model(X_tensor)
    loss = criterion(outputs, y_tensor)
    loss.backward()
    optimizer.step()

    if (epoch + 1) % 100 == 0:
        print(f'Epoch [{epoch+1}/{epochs}], Loss: {loss.item():.4f}')

# Save the trained model parameters
model_path = os.path.join(os.path.dirname(__file__), 'model.pth')
torch.save(model.state_dict(), model_path)
print(f"Model saved successfully to {model_path}")
print("Training complete!")
