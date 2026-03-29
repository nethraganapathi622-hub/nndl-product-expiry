import torch
import torch.nn as nn
import os
import numpy as np

# Re-define the MLP model architecture
class SpoilageRiskModel(nn.Module):
    def __init__(self):
        super(SpoilageRiskModel, self).__init__()
        self.layers = nn.Sequential(
            nn.Linear(4, 16),
            nn.ReLU(),
            nn.Linear(16, 8),
            nn.ReLU(),
            nn.Linear(8, 1),
            nn.Sigmoid()
        )

    def forward(self, x):
        return self.layers(x)

# Initialize model
model = SpoilageRiskModel()
model_path = os.path.join(os.path.dirname(__file__), 'model.pth')

# Load weights if available
if os.path.exists(model_path):
    model.load_state_dict(torch.load(model_path, weights_only=True))
    model.eval() # Set model to evaluation mode
else:
    print(f"Warning: {model_path} not found. Ensure train_model.py is run first.")

def predict_risk(category_id, temp, humidity, days_to_expiry):
    """
    Predict the spoilage risk of a product using the trained PyTorch model.
    Inputs:
        category_id: Int 0-5
        temp: Float, Celsius
        humidity: Float, percentage
        days_to_expiry: Float, days
    Output:
        Risk percentage (0.0 to 100.0)
    """
    if not os.path.exists(model_path):
        return 0.0 # Default if model is missing

    # Normalize inputs exactly as in training
    X = np.array([
        category_id / 5.0,
        temp / 30.0,
        humidity / 100.0,
        days_to_expiry / 100.0
    ])
    
    # Convert to tensor and add batch dimension (simulate batch size of 1)
    X_tensor = torch.FloatTensor(X).unsqueeze(0)
    
    # Run inference without tracking gradients
    with torch.no_grad():
        output = model(X_tensor)
    
    # Scale output back to 0-100%
    return float(output.item() * 100.0)

if __name__ == "__main__":
    # Test cases
    print("Testing loaded model...")
    print(f"High risk item: {predict_risk(0, 25.0, 80.0, 5.0):.2f}%")
    print(f"Low risk item: {predict_risk(5, 5.0, 40.0, 50.0):.2f}%")
