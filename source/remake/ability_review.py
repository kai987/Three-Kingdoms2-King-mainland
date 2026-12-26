"""Map 5.47 group A and Map 5.50 group B. Only exact reviewed source values are eligible.

The signed catalogs and their SAN14 transcriptions remain unchanged. Never
match display names or runtime slots. See map-547/review.tsv and map-547-b/values.tsv.
"""

# Each pair is (transcribed value, accepted review value).
ADJUSTMENTS = {
    'san14-candidate-0618': {'intellect': (69, 80)},  # 张郃
    'san14-candidate-0656': {'intellect': (33, 55)},  # 张飞
    'san14-candidate-0518': {'intellect': (58, 68)},  # 曹仁
    'san14-candidate-0460': {'politics': (71, 86)},  # 任峻
    'san14-candidate-0932': {'politics': (76, 86)},  # 刘虞
    'san14-candidate-0389': {'leadership': (79, 85)},  # 朱然
    'san14-candidate-0072': {'intellect': (76, 82)},  # 王平
    'san14-candidate-0720': {'politics': (81, 87)},  # 邓艾
    'san14-candidate-0897': {'politics': (66, 76)},  # 陆胤
    'san14-candidate-0045': {'leadership': (79, 84)},  # 王基
    'san14-candidate-0952': {'leadership': (76, 83)},  # 刘备
    'san14-candidate-0279': {'intellect': (73, 81), 'politics': (51, 65)},  # 皇甫嵩
    'san14-candidate-0114': {'intellect': (55, 66)},  # 夏侯渊
    'san14-candidate-0515': {'intellect': (40, 50)},  # 曹彰
    'san14-candidate-0863': {'intellect': (68, 78)},  # 杨洪
    'san14-candidate-0844': {'intellect': (60, 74), 'politics': (78, 84)},  # 毛玠
    'san14-candidate-0978': {'politics': (77, 85)},  # 吕乂
    'san14-candidate-0613': {'politics': (77, 83), 'charisma': (75, 84)},  # 张嶷
    'san14-candidate-0141': {'politics': (57, 65), 'charisma': (66, 80)},  # 轲比能
    'san14-candidate-0099': {'leadership': (76, 82)},  # 霍峻
    'san14-candidate-0102': {'martial_strength': (84, 88)},  # 乐进
    'san14-candidate-0974': {'martial_strength': (89, 91)},  # 凌统
    'san14-candidate-0294': {'politics': (79, 85)},  # 胡质
    'san14-candidate-0124': {'politics': (74, 81)},  # 夏侯惇
    'san14-candidate-0601': {'charisma': (62, 70)},  # 张燕
    'san14-candidate-0768': {'charisma': (79, 84)},  # 马忠
    'san14-candidate-0412': {'charisma': (75, 78)},  # 蒋钦
    'san14-candidate-0740': {'intellect': (52, 65), 'charisma': (55, 69)},  # 蹋顿
    'san14-candidate-0712': {'intellect': (72, 80), 'politics': (74, 81)},  # 田畴
    'san14-candidate-0150': {'politics': (75, 82)},  # 韩暨
    'san14-candidate-0079': {'politics': (82, 86)},  # 王连
    'san14-candidate-0381': {'politics': (56, 68), 'charisma': (59, 72)},  # 朱桓
    'san14-candidate-0189': {'charisma': (39, 49)},  # 魏延
    'san14-candidate-0814': {'charisma': (70, 77)},  # 文聘
    'san14-candidate-0980': {'politics': (72, 80)},  # 吕虔
    'san14-candidate-0236': {'politics': (75, 83)},  # 牵招
}

# Group B final decisions, including the later B01 vote. B11/B27 unchanged.
GROUP_B = {
    'san14-candidate-0945': {'intellect': (9, 38), 'politics': (4, 50)},  # 刘禅
    'san14-candidate-0987': {'leadership': (95, 90)},  # 吕布
    'san14-candidate-0765': {'leadership': (64, 58)},  # 马谡
    'san14-candidate-0428': {'leadership': (81, 85)},  # 徐荣
    'san14-candidate-0191': {'intellect': (50, 60)},  # 曲义
    'san14-candidate-0254': {'intellect': (60, 69)},  # 高顺
    'san14-candidate-0132': {'intellect': (6, 24)},  # 何进
    'san14-candidate-0938': {'intellect': (9, 18)},  # 刘璋
    'san14-candidate-0530': {'intellect': (59, 64)},  # 曹髦
    'san14-candidate-0041': {'leadership': (72, 76)},  # 王异
    'san14-candidate-0318': {'intellect': (76, 79)},  # 蔡琰
    'san14-candidate-0761': {'intellect': (64, 74)},  # 马钧
    'san14-candidate-0950': {'politics': (81, 85)},  # 刘巴
    'san14-candidate-0706': {'intellect': (71, 76)},  # 丁奉
    'san14-candidate-0060': {'leadership': (81, 87)},  # 王濬
    'san14-candidate-0752': {'politics': (80, 86)},  # 杜预
    'san14-candidate-0773': {'intellect': (78, 81)},  # 马隆
    'san14-candidate-0290': {'leadership': (74, 80)},  # 吾彦
    'san14-candidate-0726': {'charisma': (80, 84)},  # 陶璜
    'san14-candidate-0890': {'leadership': (84, 87)},  # 罗宪
    'san14-candidate-0634': {'politics': (70, 73)},  # 张承
    'san14-candidate-0715': {'intellect': (80, 84)},  # 田豫
    'san14-candidate-0147': {'leadership': (96, 94)},  # 关羽
    'san14-candidate-0186': {'leadership': (86, 83)},  # 颜良
    'san14-candidate-0781': {'politics': (28, 36)},  # 潘璋
    'san14-candidate-0407': {'charisma': (47, 56)},  # 蒋干
    'san14-candidate-0592': {'politics': (73, 78)},  # 段煨
    'san14-candidate-0545': {'martial_strength': (75, 80)},  # 孙观
    'san14-candidate-0683': {'charisma': (64, 74)},  # 陈登
    'san14-candidate-0091': {'charisma': (14, 48)},  # 华歆
    'san14-candidate-0152': {'politics': (56, 62)},  # 毌丘俭
    'san14-candidate-0742': {'politics': (53, 66)},  # 唐彬
    'san14-candidate-0851': {'intellect': (53, 62)},  # 游楚
    'san14-candidate-0756': {'intellect': (74, 79)},  # 裴潜
}

ADJUSTMENTS.update(GROUP_B)
