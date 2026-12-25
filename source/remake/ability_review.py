"""Map 5.47 group A. Only exact reviewed source values are eligible.

The signed catalogs and their SAN14 transcriptions remain unchanged. Never
match display names or runtime slots. Review IDs and votes live in review.tsv.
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
