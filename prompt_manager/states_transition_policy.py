class StatestransitionPolicy:
    """Central management of all transition rules"""
    transitionPolicy = {
        "opening": '''
            Directly enter ask_intent stage.
        ''',
        "ask_intent":'''
            If user has purchase intent: enter ask_brand_budget stage,
            No intent: enter end stage
        ''',
        "ask_brand_budget":'''
            If user clearly expresses preferred brand and purchase budget: enter recommend stage.
            If user expresses unclear: enter ask_brand_budget stage to continue asking.
        ''',
        "recommend": '''
            If user interested: enter schedule_visit stage,
            Not interested: enter ask_concerns stage.
        ''',
        "ask_concerns":'''
            Customer has realistic obstacles, money, no time, decision not with customer: enter PROMOTION stage.
            Customer encountered obstacles but expressed unclear, not specific: enter ASK_CONCERNS, continue asking specific concerns
            Customer clearly doesn't want to buy car: enter END stage
        ''',
        "promotion":'''
            After PROMOTION still refuse, unwilling to buy car: enter END stage.
            After PROMOTION convinced, considering buying car: SCHEDULE_VISIT.
        ''',
        "schedule_visit":'''
            If customer clearly expressed suitable to come to store or test drive: enter END stage.
            If customer failed to clearly express time to come to store: enter schedule_visit stage, re-ask.
        '''
    }
    @classmethod
    def get(cls, state: str) -> str:
        return cls.transitionPolicy[state]
