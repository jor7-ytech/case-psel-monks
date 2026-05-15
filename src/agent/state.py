from langgraph.graph import MessagesState


class AgentState(MessagesState):
    """Estado do grafo. Estende MessagesState com o reducer add_messages."""
