"""Drug interaction prediction service using GNN model.

This version uses lazy imports to handle torch_geometric compatibility issues.
The model will only be loaded when needed, and gracefully returns fallback data
if dependencies are not available.
"""
import inspect
import os
from typing import Dict, List, Optional

from app.config import settings

# Global state
_model_loaded = False
_model = None
_node_to_idx = None
_idx_to_node = None
_z = None
_device = None
_load_error = None


def _lazy_load_model():
    """Lazy load the GNN model and all dependencies."""
    global _model_loaded, _model, _node_to_idx, _idx_to_node, _z, _device, _load_error
    
    if _model_loaded:
        return _model is not None
    
    _model_loaded = True
    
    try:
        import torch
        import torch.nn.functional as F
        import numpy as np
        import networkx as nx
        import pandas as pd
        
        # Try torch_geometric import
        from torch_geometric.nn import GCNConv
        from torch_geometric.data import Data
        
        # Config
        HIDDEN_DIM = 64
        NUM_LAYERS = 3
        DROPOUT = 0.3
        SEED = 42
        
        torch.manual_seed(SEED)
        np.random.seed(SEED)
        
        # Check model path
        checkpoint_path = settings.model_path
        if not os.path.exists(checkpoint_path):
            _load_error = f"Model checkpoint not found: {checkpoint_path}"
            print(_load_error)
            return False
        
        # Define model class
        class LinkPredGNN(torch.nn.Module):
            def __init__(self, input_dim, hidden_dim, num_layers=3, dropout=0.3):
                super(LinkPredGNN, self).__init__()
                self.dropout = dropout
                self.convs = torch.nn.ModuleList()
                self.convs.append(GCNConv(input_dim, hidden_dim))
                for _ in range(num_layers - 1):
                    self.convs.append(GCNConv(hidden_dim, hidden_dim))
                self.lin1 = torch.nn.Linear(hidden_dim * 2, hidden_dim)
                self.lin2 = torch.nn.Linear(hidden_dim, 1)

            def encode(self, x, edge_index):
                for i, conv in enumerate(self.convs):
                    x = conv(x, edge_index)
                    if i < len(self.convs) - 1:
                        x = F.relu(x)
                        x = F.dropout(x, p=self.dropout, training=self.training)
                return x

            def decode(self, z, edge_label_index):
                src = z[edge_label_index[0]]
                dst = z[edge_label_index[1]]
                x = torch.cat([src, dst], dim=-1)
                x = F.relu(self.lin1(x))
                x = F.dropout(x, p=self.dropout, training=self.training)
                x = self.lin2(x)
                return x.squeeze()
        
        print("Loading GNN model...")
        
        # Add safe globals for numpy (torch >= 2.0 only)
        try:
            import torch.serialization
            safe_globals = []
            scalar_global = getattr(getattr(np, 'core', None), 'multiarray', None)
            if scalar_global is not None and hasattr(scalar_global, 'scalar'):
                safe_globals.append(scalar_global.scalar)
            if hasattr(np, 'dtype'):
                safe_globals.append(np.dtype)
            if safe_globals and hasattr(torch.serialization, 'add_safe_globals'):
                torch.serialization.add_safe_globals(safe_globals)
        except Exception:
            pass  # Proceed even if allowlisting fails

        torch_load_kwargs = {"map_location": "cpu"}
        try:
            load_signature = inspect.signature(torch.load)
            if "weights_only" in load_signature.parameters:
                torch_load_kwargs["weights_only"] = False
        except (TypeError, ValueError):
            pass

        try:
            ckpt = torch.load(checkpoint_path, **torch_load_kwargs)
        except TypeError:
            torch_load_kwargs.pop("weights_only", None)
            ckpt = torch.load(checkpoint_path, map_location='cpu')
        except Exception as load_err:
            if "weights_only" in str(load_err):
                ckpt = torch.load(checkpoint_path, map_location='cpu', weights_only=False)
            else:
                raise
        model_state = ckpt.get('model_state_dict', ckpt.get('model_state'))
        _node_to_idx = ckpt['node_to_idx']
        _idx_to_node = ckpt['idx_to_node']
        
        print(f"Loaded mapping: {len(_node_to_idx)} nodes")
        
        # Load data files using pandas to match training/inference scripts
        datadir = settings.data_dir
        try:
            dd_edges_df = pd.read_csv(os.path.join(datadir, 'ChCh-Miner_durgbank-chem-chem.tsv'), sep='\t', header=None)
            dg_edges_df = pd.read_csv(os.path.join(datadir, 'ChG-Miner_miner-chem-gene.tsv'), sep='\t')
            gp_edges_df = pd.read_csv(os.path.join(datadir, 'GP-Miner_miner-gene-protein.tsv'), sep='\t')
            pp_edges_df = pd.read_csv(os.path.join(datadir, 'PP-Decagon_ppi.csv'), header=None)
        except Exception as e:
            print(f"Error loading data files: {e}")
            return False
        
        num_nodes = len(_node_to_idx)
        
        # Build graph
        G = nx.Graph()
        for node_name, idx in _node_to_idx.items():
            if node_name.startswith('drug_'):
                nt = 0
            elif node_name.startswith('gene_'):
                nt = 1
            elif node_name.startswith('protein_'):
                nt = 2
            else:
                nt = -1
            G.add_node(node_name, node_type=nt)
        
        # Add edges to graph
        for _, row in dd_edges_df.iterrows():
            a = str(row.iloc[0]); b = str(row.iloc[1])
            src = f"drug_{a}"; dst = f"drug_{b}"
            if src in _node_to_idx and dst in _node_to_idx:
                G.add_edge(src, dst, edge_type=0)
        
        for _, row in dg_edges_df.iterrows():
            src = f"drug_{row.iloc[0]}"; dst = f"gene_{row.iloc[1]}"
            if src in _node_to_idx and dst in _node_to_idx:
                G.add_edge(src, dst, edge_type=1)
        
        for _, row in gp_edges_df.iterrows():
            src = f"gene_{row.iloc[0]}"; dst = f"protein_{row.iloc[1]}"
            if src in _node_to_idx and dst in _node_to_idx:
                G.add_edge(src, dst, edge_type=2)
        
        for _, row in pp_edges_df.iterrows():
            src = f"protein_{row.iloc[0]}"; dst = f"protein_{row.iloc[1]}"
            if src in _node_to_idx and dst in _node_to_idx:
                G.add_edge(src, dst, edge_type=3)
        
        # Build train pairs
        dd_pairs_set = set()
        for _, row in dd_edges_df.iterrows():
            a = str(row.iloc[0]); b = str(row.iloc[1])
            src = f"drug_{a}"; dst = f"drug_{b}"
            if src in _node_to_idx and dst in _node_to_idx:
                u = _node_to_idx[src]; v = _node_to_idx[dst]
                p = (u, v) if u <= v else (v, u)
                dd_pairs_set.add(p)
        
        dd_pairs = sorted(list(dd_pairs_set))
        rng = np.random.RandomState(SEED)
        perm = rng.permutation(len(dd_pairs))
        train_cut = int(0.8 * len(dd_pairs))
        train_pairs = [dd_pairs[i] for i in perm[:train_cut]]
        
        # Build adjacency edges
        adj_edges = []
        for _, row in dg_edges_df.iterrows():
            src = f"drug_{row.iloc[0]}"; dst = f"gene_{row.iloc[1]}"
            if src in _node_to_idx and dst in _node_to_idx:
                u = _node_to_idx[src]; v = _node_to_idx[dst]
                adj_edges.append([u, v]); adj_edges.append([v, u])
        
        for _, row in gp_edges_df.iterrows():
            src = f"gene_{row.iloc[0]}"; dst = f"protein_{row.iloc[1]}"
            if src in _node_to_idx and dst in _node_to_idx:
                u = _node_to_idx[src]; v = _node_to_idx[dst]
                adj_edges.append([u, v]); adj_edges.append([v, u])
        
        for _, row in pp_edges_df.iterrows():
            src = f"protein_{row.iloc[0]}"; dst = f"protein_{row.iloc[1]}"
            if src in _node_to_idx and dst in _node_to_idx:
                u = _node_to_idx[src]; v = _node_to_idx[dst]
                adj_edges.append([u, v]); adj_edges.append([v, u])
        
        for u, v in train_pairs:
            adj_edges.append([u, v]); adj_edges.append([v, u])
        
        adj_edge_index = torch.tensor(adj_edges, dtype=torch.long).t().contiguous()
        
        # Build node features
        node_types = nx.get_node_attributes(G, 'node_type')
        degrees_dict = dict(G.degree())
        max_degree = max(degrees_dict.values()) if len(degrees_dict) > 0 else 1
        degrees = np.array([degrees_dict.get(n, 0) for n in _node_to_idx.keys()], dtype=np.float32)
        degrees /= max_degree
        
        node_type_vec = np.zeros(len(_node_to_idx), dtype=np.int64)
        for i, n in enumerate(_node_to_idx.keys()):
            t = node_types.get(n)
            if t is None:
                if n.startswith('drug_'):
                    t = 0
                elif n.startswith('gene_'):
                    t = 1
                elif n.startswith('protein_'):
                    t = 2
                else:
                    t = 0
            node_type_vec[i] = t
        
        one_hot = np.eye(3, dtype=np.float32)[node_type_vec]
        node_features = np.hstack([one_hot, degrees[:, None]])
        node_features = torch.from_numpy(node_features)
        
        # Create PyG data
        data = Data(x=node_features, edge_index=adj_edge_index)
        data.num_nodes = num_nodes
        
        # Load model
        _device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        input_dim = data.x.size(1)
        _model = LinkPredGNN(input_dim=input_dim, hidden_dim=HIDDEN_DIM, num_layers=NUM_LAYERS, dropout=DROPOUT).to(_device)
        _model.load_state_dict(model_state)
        _model.eval()
        
        # Compute embeddings    
        data = data.to(_device)
        with torch.no_grad():
            _z = _model.encode(data.x, data.edge_index)
        
        print("GNN model loaded successfully!")
        return True
        
    except Exception as e:
        _load_error = str(e)
        print(f"Warning: Could not load GNN model: {e}")
        return False


def predict_interaction(drug_a_id: str, drug_b_id: str, threshold: float = 0.5) -> Dict:
    """
    Predict interaction between two drugs.
    drug_a_id, drug_b_id: DrugBank IDs (e.g., "DB00682")
    Returns: dict with probability, has_interaction, confidence_level
    """
    import torch
    
    if not _lazy_load_model():
        return {
            'drug_a': drug_a_id,
            'drug_b': drug_b_id,
            'probability': 0.0,
            'has_interaction': False,
            'confidence_level': 'unavailable',
            'found': False,
            'error': f'model_not_available: {_load_error}'
        }
    
    node_a = f"drug_{drug_a_id}"
    node_b = f"drug_{drug_b_id}"
    
    if node_a not in _node_to_idx:
        return {
            'error': 'drug_not_found',
            'drug_id': drug_a_id,
            'found': False
        }
    
    if node_b not in _node_to_idx:
        return {
            'error': 'drug_not_found',
            'drug_id': drug_b_id,
            'found': False
        }
    
    a_idx = _node_to_idx[node_a]
    b_idx = _node_to_idx[node_b]
    
    edge_idx = torch.tensor([[a_idx], [b_idx]], dtype=torch.long, device=_device)
    
    with torch.no_grad():
        logit = _model.decode(_z, edge_idx).item()
        prob = float(torch.sigmoid(torch.tensor(logit)).item())
    
    has_interaction = prob >= threshold
    
    if prob >= 0.8:
        confidence_level = "high"
    elif prob >= 0.6:
        confidence_level = "medium"
    elif prob >= 0.4:
        confidence_level = "low"
    else:
        confidence_level = "very low"
    label = "Interacts" if prob >= threshold else "No Interaction"
    print({'drug_a': drug_a_id, 'drug_b': drug_b_id, 'prob': prob, 'label': label})
    return {
        'drug_a': drug_a_id,
        'drug_b': drug_b_id,
        'probability': prob,
        'has_interaction': has_interaction,
        'confidence_level': confidence_level,
        'found': True
    }


def check_drug_exists(drug_id: str) -> bool:
    """Check if a drug exists in the model."""
    if not _lazy_load_model():
        return False
    node = f"drug_{drug_id}"
    return node in _node_to_idx


def get_all_drug_ids() -> List[str]:
    """Get all DrugBank IDs in the model."""
    if not _lazy_load_model():
        return []
    drugs = []
    for node in _node_to_idx.keys():
        if node.startswith("drug_"):
            drugs.append(node.replace("drug_", ""))
    return drugs


# Alias for backward compatibility
def load_model():
    """Load the model (for pre-loading at startup)."""
    return _lazy_load_model()
