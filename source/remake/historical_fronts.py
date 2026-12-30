"""Dated opening deployments, in game troops. See docs/historical-fronts.md.

Each faction has (reinforced city totals, source cities). Keys are the
scenario's actual posts, not modern names or literal battlefield headcounts.
Only active troops within one faction can move.
"""

FRONTS = {
    'mainland190-01': {
        'dong_zhuo': ({'henan': 70_000}, ('jingzhao', 'hedong', 'fufeng')),
    },
    'mainland191-10': {
        'liu_biao': ({'xiangyang': 12_000}, ('nanjun', 'jiangxia', 'yiyang')),
    },
    'mainland194-06': {
        'lubu': ({'dongjun': 18_000}, ('dongping', 'shanyang')),
        'wei': ({'jiyin': 16_000}, ('yingchuan',)),
    },
    'mainland198-03': {
        'wei': ({'yingchuan': 22_000}, ('chenliu', 'dongjun', 'shanyang', 'dongping')),
    },
    'mainland200-01': {
        'yuan_shao': ({'wei': 60_000}, ('shangdang', 'liaoxi', 'jinan', 'qi', 'beihai', 'xihe')),
        'wei': ({'dongjun': 11_000, 'chenliu': 9_000},
                ('hedong', 'fufeng', 'jingzhao', 'jiujiang', 'xincheng', 'runan')),
    },
    'mainland202-06': {
        'yuan_shang': ({'wei': 30_000}, ('anping', 'zhongshan', 'changshan', 'qinghe')),
        'wei': ({'dongjun': 18_000}, ('runan', 'hedong', 'shanyang', 'dongping')),
    },
    'mainland207-09': {
        'wei': ({'liaoxi': 28_000}, ('xihe', 'runan', 'fufeng')),
    },
    'mainland208-10': {
        'wei': ({'nanjun': 90_000, 'xiangyang': 10_000, 'yiling': 6_000, 'yiyang': 20_000},
                ('liaoxi', 'xihe', 'fufeng', 'jingzhao', 'runan', 'jiujiang', 'xincheng')),
        'wu': ({'chaisang': 9_000, 'wuchang': 8_000, 'qichun': 12_000},
               ('wujun', 'danyang', 'kuaiji', 'xindu', 'yuzhang', 'poyang')),
    },
    'mainland211-07-tongguan': {
        'wei': ({'hongnong': 38_000, 'hedong': 25_000},
                ('liaoxi', 'xihe', 'runan', 'jiujiang', 'yiyang', 'xincheng')),
        'ma_teng': ({'fengyi': 17_500, 'fufeng': 14_500}, ('tianshui', 'anding', 'wuwei')),
    },
    'mainland212-12': {
        'shu': ({'jiameng': 9_000, 'fuxian': 17_000}, ('wuling', 'lingling', 'guiyang', 'changsha')),
        'liu_zhang': ({'guanghan': 14_000, 'zitong': 7_000},
                      ('bajun', 'zangke', 'wenshan', 'fuling', 'baxi')),
    },
    'mainland215-08': {
        'wei': ({'hefei': 7_500}, ('jiujiang',)),
        'wu': ({'lujiang': 29_000, 'danyang': 25_000},
               ('wujun', 'kuaiji', 'guiyang', 'linhe', 'yulin', 'hepu', 'yuzhang')),
    },
    'mainland217-07': {
        'shu': ({'jiameng': 19_000, 'baxi': 16_000, 'zitong': 12_000},
                ('guanghan', 'wenshan', 'badong', 'lingling', 'wuling')),
    },
    'mainland219-07': {
        'shu': ({'nanjun': 30_000}, ('lingling', 'wuling', 'baxi', 'guanghan', 'wenshan')),
        'wei': ({'xiangyang': 30_000, 'nanyang': 15_000}, ('runan', 'liaoxi', 'fufeng')),
    },
    'mainland221-07': {
        'shu': ({'badong': 35_000}, ('fuling', 'wenshan', 'guanghan', 'baxi', 'zangke')),
        'wu': ({'yiling': 9_000, 'yidu': 17_000, 'nanjun': 17_000},
               ('wujun', 'kuaiji', 'hepu', 'yulin', 'lingling', 'yuzhang')),
    },
    'mainland225-07': {
        'shu': ({'yuexi': 16_000, 'zhuti': 15_000, 'yongchang': 10_000},
                ('guanghan', 'fuling', 'wenshan', 'baxi', 'shujun')),
        'nanman': ({'jianning': 15_000}, ('xinggu', 'yunnan')),
    },
    'mainland227-02': {
        'shu': ({'hanzhong': 36_000}, ('guanghan', 'fuling', 'zangke', 'wenshan', 'baxi')),
    },
    'mainland234-02': {
        'shu': ({'hanzhong': 48_000}, ('fuling', 'zangke', 'badong')),
        'wei': ({'fufeng': 42_000}, ('beihai', 'liaoxi', 'runan', 'yiyang')),
    },
    'mainland238-01': {
        'wei': ({'liaoxi': 32_000}, ('beihai', 'runan', 'yiyang')),
    },
    'mainland263-05': {
        'wei': ({'jingzhao': 52_000, 'fufeng': 45_000, 'tianshui': 30_000},
                ('liaodong', 'jiujiang', 'runan', 'nanyang', 'xiangyang')),
        'shu': ({'hanzhong': 34_000, 'wudu': 25_000}, ('fuling', 'zangke', 'badong')),
    },
}
