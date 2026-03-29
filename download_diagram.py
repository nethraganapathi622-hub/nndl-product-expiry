import base64
import json
import urllib.request
import os

mermaid_code = '''graph LR
    subgraph Input Layer
        I1(Category ID)
        I2(Temperature C)
        I3(Humidity)
        I4(Days to Expiry)
    end

    subgraph Hidden Layer 1: 16 Neurons
        H1A(Neuron 1)
        H1B(...)
        H1C(Neuron 16)
        R1[ReLU]
    end

    subgraph Hidden Layer 2: 8 Neurons
        H2A(Neuron 1)
        H2B(...)
        H2C(Neuron 8)
        R2[ReLU]
    end

    subgraph Output Layer
        O1(Output Neuron)
        S1[Sigmoid]
    end

    I1 --> H1A
    I2 --> H1A
    I3 --> H1A
    I4 --> H1A
    
    I1 --> H1B
    I2 --> H1B
    I3 --> H1B
    I4 --> H1B
    
    I1 --> H1C
    I2 --> H1C
    I3 --> H1C
    I4 --> H1C

    H1A --> R1
    H1B --> R1
    H1C --> R1

    R1 --> H2A
    R1 --> H2B
    R1 --> H2C

    H2A --> R2
    H2B --> R2
    H2C --> R2

    R2 --> O1
    O1 --> S1

    S1 --> FinalRisk(Spoilage Risk)
    
    classDef input fill:#2b3a42,stroke:#3b82f6,color:white
    classDef hidden fill:#2b3a42,stroke:#8b5cf6,color:white
    classDef output fill:#2b3a42,stroke:#10b981,color:white
    classDef act fill:#1e293b,stroke:#f59e0b,color:white
    
    class I1,I2,I3,I4 input
    class H1A,H1B,H1C,H2A,H2B,H2C hidden
    class O1 output
    class R1,R2,S1 act
'''

try:
    state = {"code": mermaid_code, "mermaid": {"theme": "default"}}
    json_str = json.dumps(state)
    encoded = base64.b64encode(json_str.encode('utf-8')).decode('utf-8')
    url = f"https://mermaid.ink/img/{encoded}?type=png&bgColor=!white"
    
    req = urllib.request.Request(
        url, 
        data=None, 
        headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'image/png'
        }
    )
    
    output_path = os.path.join(os.path.dirname(__file__), 'nndl_architecture.png')
    
    with urllib.request.urlopen(req) as response, open(output_path, 'wb') as out_file:
        out_file.write(response.read())
        
    print(f"Successfully saved architecture diagram to {output_path}")
except Exception as e:
    print(f"Error downloading image: {e}")
