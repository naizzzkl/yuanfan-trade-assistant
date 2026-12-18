import os

os.environ.setdefault("DO_NOT_TRACK", "true")
from lfx.custom import Component
from lfx.graph import Graph
from lfx.io import DataInput, Output, StrInput
from lfx.schema import Data


class Question(Component):
    display_name = "问题与上下文"
    inputs = [StrInput(name="question"), StrInput(name="previous", required=False)]
    outputs = [Output(name="plan", method="route")]

    def route(self) -> Data:
        from business import plan

        return Data(data=plan(self.question, self.previous))


class Evidence(Component):
    display_name = "订单分析与规则召回"
    inputs = [DataInput(name="request")]
    outputs = [Output(name="evidence", method="lookup")]

    def lookup(self) -> Data:
        from business import lookup

        return Data(data=lookup(self.request.data))


class Report(Component):
    display_name = "生成带来源的答复"
    inputs = [DataInput(name="facts")]
    outputs = [Output(name="answer", method="respond")]

    def respond(self) -> Data:
        from business import respond

        return Data(data=respond(self.facts.data))


async def run(question, previous=""):
    start = Question(question=question, previous=previous)
    tools = Evidence().set(request=start.route)
    end = Report().set(facts=tools.lookup)
    graph = Graph(start=start, end=end, flow_name="跨境经营问答")
    async for step in graph.async_start(max_iterations=6):
        if hasattr(step, "valid") and not step.valid:
            raise RuntimeError("Workflow step failed")
    return end.get_output("answer").value.data
