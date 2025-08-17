from typing import List
from bot import Bot
from type.poker_action import PokerAction
from type.round_state import RoundStateClient
import eval7
import random

class SimplePlayer(Bot):
    def __init__(self):
        super().__init__()
        self.hand = []
        self.my_stack = 0
        self.big_blind_amount = 0

    def on_start(self, starting_chips: int, player_hands: List[str], blind_amount: int, big_blind_player_id: int, small_blind_player_id: int, all_players: List[int]):
        self.hand = player_hands

    def on_round_start(self, round_state: RoundStateClient, remaining_chips: int):
        pass

    def get_action(self, round_state: RoundStateClient, remaining_chips: int):
        key = self.id if self.id is not None else 0
        if key in round_state.player_bets:
            my_bet = round_state.player_bets[key]
        elif str(key) in round_state.player_bets:
            my_bet = round_state.player_bets[str(key)]  # type: ignore
        else:
            my_bet = 0
        amount_to_call = round_state.current_bet - my_bet
        pot = round_state.pot

        # Preflop: Use hand equity for better decision-making
        if round_state.round_num == 1:
            equity = self.preflop_equity(self.hand, trials=500)
            if equity >= 0.65:
                # Strong hand: raise big
                raise_amt = min(int(0.9 * remaining_chips), remaining_chips)
                return PokerAction.RAISE, raise_amt if amount_to_call == 0 else max(raise_amt, amount_to_call)
            elif equity >= 0.53:
                # Marginally strong: call or raise small
                if amount_to_call == 0:
                    raise_amt = min(int(0.5 * remaining_chips), remaining_chips)
                    return PokerAction.RAISE, raise_amt
                return PokerAction.CALL, amount_to_call
            elif equity >= 0.45:
                # Weak-ish hand: just call small bet, avoid raising
                if amount_to_call <= 0.1 * remaining_chips:
                    return PokerAction.CALL, amount_to_call
                return PokerAction.FOLD, 0
            else:
                # Trash hand: fold
                return PokerAction.FOLD, 0

        # Postflop: Estimate equity vs. a random hand
        board = getattr(round_state, 'community_cards', [])
        hole = self.hand

        if board:
            full_board = board.copy()
            equity = self.postflop_equity(hole, full_board, trials=300)
        else:
            equity = self.preflop_equity(hole, trials=300)

        # Dynamic postflop action
        if equity > 0.8:
            # Very strong hand: bet or raise big
            raise_amt = min(int(0.9 * remaining_chips), remaining_chips)
            return PokerAction.RAISE, raise_amt if amount_to_call <= raise_amt else PokerAction.CALL, amount_to_call
        elif equity > 0.6:
            # Strong: value bet
            if amount_to_call == 0:
                raise_amt = min(int(0.5 * remaining_chips), remaining_chips)
                return PokerAction.RAISE, raise_amt
            else:
                return PokerAction.CALL, amount_to_call
        elif equity > 0.45:
            # Weak but not awful: check/call small, fold to big
            if amount_to_call == 0:
                return PokerAction.CHECK, 0
            elif amount_to_call < 0.15 * remaining_chips:
                return PokerAction.CALL, amount_to_call
            else:
                return PokerAction.FOLD, 0
        else:
            # Bluff sometimes if checked to, else fold
            if amount_to_call == 0 and random.random() < 0.1:
                raise_amt = min(int(0.3 * remaining_chips), remaining_chips)
                return PokerAction.RAISE, raise_amt
            else:
                return PokerAction.FOLD, 0

    def preflop_equity(self, hole_cards: List[str], trials: int = 500) -> float:
        deck = eval7.Deck()
        hole = [eval7.Card(c) for c in hole_cards]
        for c in hole:
            deck.cards.remove(c)
        wins = 0
        for _ in range(trials):
            deck.shuffle()
            sample = deck.peek(7)
            opp = sample[:2]
            board = sample[2:]
            our_score = eval7.evaluate(hole + board)
            opp_score = eval7.evaluate(opp + board)
            if our_score > opp_score:
                wins += 1
            elif our_score == opp_score:
                wins += 0.5
        return wins / trials

    def postflop_equity(self, hole_cards: List[str], board_cards: List[str], trials: int = 300) -> float:
        deck = eval7.Deck()
        hole = [eval7.Card(c) for c in hole_cards]
        board = [eval7.Card(c) for c in board_cards]
        for c in hole + board:
            deck.cards.remove(c)
        wins = 0
        need = 5 - len(board)
        for _ in range(trials):
            deck.shuffle()
            opp = deck.peek(2)
            new_board = board + deck.peek(need)
            our_score = eval7.evaluate(hole + new_board)
            opp_score = eval7.evaluate(list(opp) + new_board)
            if our_score > opp_score:
                wins += 1
            elif our_score == opp_score:
                wins += 0.5
        return wins / trials

    def on_end_round(self, round_state: RoundStateClient, remaining_chips: int):
        pass

    def on_end_game(self, round_state: RoundStateClient, player_score: float, all_scores: dict, active_players_hands: dict):
        pass
