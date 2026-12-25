"""Build compact category embeddings with CLIP's paired text encoder once."""
from pathlib import Path
import json, numpy as np, onnxruntime as ort
from tokenizers import Tokenizer
# Display label | English product description | additional aliases for the optional title check
items = """手机壳|a protective case for a smartphone|保护壳 手机套 phonecase 手机保护套 手机保护壳 硅胶壳
运动鞋|a single running shoe, a sneaker|跑鞋 篮球鞋 休闲鞋 球鞋 训练鞋 sneaker trainers runningshoe
双肩包|a backpack|背包 书包 backpack
耳机|a pair of headphones or wireless earbuds|headphones headset earbuds 耳麦
帽子|a baseball cap|棒球帽 鸭舌帽 遮阳帽 渔夫帽 baseballcap
水杯|a travel coffee mug, a tumbler with a handle|保温杯 随行杯 马克杯 咖啡杯 吸管杯 玻璃杯 水壶 mug tumbler
卫衣|a folded sweatshirt|套头衫 hoodie sweatshirt
手提包|a leather shoulder handbag|单肩包 手袋 斜挎包 女包 腋下包 托特包 handbag
衬衫|a button-down dress shirt|衬衣 dressshirt
T恤|a short sleeve t-shirt|短袖 t-shirt tshirt
连衣裙|a dress|长裙 短裙 dress
夹克|a jacket|外套 风衣 羽绒服 jacket
长裤|a pair of trousers|牛仔裤 裤子 休闲裤 pants jeans
短裤|shorts|shorts
毛衣|a knitted sweater|针织衫 sweater
袜子|a pair of socks|长袜 短袜 socks
围巾|a scarf|scarf
手套|a pair of gloves|gloves
靴子|a leather boot|短靴 长靴 雪地靴 boots
凉鞋|a sandal|拖鞋 sandal slipper
高跟鞋|a high heel shoe|高跟单鞋
皮鞋|a leather dress shoe|乐福鞋
钱包|a wallet|卡包 wallet
皮带|a belt|腰带 belt
眼镜|a pair of eyeglasses or sunglasses|墨镜 太阳镜 sunglasses
手表|a wristwatch|腕表 watch
手链|a bracelet|手镯 bracelet
项链|a necklace|necklace
戒指|a ring, jewelry|指环
耳环|earrings|耳饰 耳钉 earrings
手机|a smartphone|smartphone
平板电脑|a tablet computer|ipad
笔记本电脑|a laptop computer|laptop
相机|a digital camera|照相机 camera
键盘|a computer keyboard|keyboard
鼠标|a computer mouse|mouse
音箱|a bluetooth speaker|音响 speaker
充电器|a power adapter charger|充电头 charger
数据线|a USB cable|充电线 cable
椅子|a chair|办公椅 餐椅 靠椅 chair
桌子|a table or desk|餐桌 书桌 办公桌 茶几 desk
沙发|a sofa|sofa
柜子|a cabinet|衣柜 书柜 鞋柜
灯具|a table lamp|台灯 吊灯 落地灯 lamp
抱枕|a pillow|枕头 靠垫 pillow
雨伞|an umbrella|遮阳伞 umbrella
香水|a perfume bottle|perfume
口红|a lipstick|唇膏 lipstick
护肤品|a bottle of skincare cream|面霜 精华液 洗面奶
玩偶|a plush toy|毛绒玩具 公仔
行李箱|a rolling suitcase|拉杆箱 suitcase
其他|an unrelated object, packaging, artwork or a landscape|"""
labels, aliases, captions=[],[],[]
for item in items.splitlines():
    label,desc,words=item.split('|')
    labels.append(label)
    aliases.append([label]+words.split())
    captions.extend([f'a product photo of {desc}.',f'a photo of {desc} on a white background.',f'a close up of {desc}.'])
tok=Tokenizer.from_file('.work/tokenizer.json')
s=ort.InferenceSession('.work/text_model_quantized.onnx', providers=['CPUExecutionProvider'])
vec=[]
for cap in captions:
    ids=tok.encode(cap).ids
    v=s.run(None,{'input_ids':np.array([ids],np.int64)})[0][0]
    vec.append(v/np.linalg.norm(v))
vec=np.array(vec).reshape(len(labels),3,-1).mean(axis=1)
np.save('models/categories.npy',vec/np.linalg.norm(vec,axis=1,keepdims=True))
Path('models/labels.json').write_text(json.dumps(aliases,ensure_ascii=False),encoding='utf-8')
print(len(labels), "categories")
