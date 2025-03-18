import pickle

with open('models/08dd5d2d-d065-4a62-82fd-22eb4090c26c_model.pkl', 'rb') as f:
    data = pickle.load(f)


print(type(data))
print(data)