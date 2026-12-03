# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Short, memorable three-word tags for idea ids, e.g. sensible-sorbet-pheasant.

An idea id is a long number that people misread and agents mis-copy. Its tag is
computed from the id alone: SHA-256 of `idea:<id>` picks one word from each of
three lists. So an id has the same tag on every machine and in every version of
this CLI, and other Co-Scientist surfaces that compute tags the same way show
the same one.

The lists below are frozen. Changing, adding, removing or reordering a word
changes the tags of most ideas, including the tags users have already written
down, and `tests/slug_test.py` pins some of them for that reason. The lists
were screened for words, and pairs of words, that read as offensive; if a tag
ever does, report it rather than editing a list here.

Two ids can share a tag: with 40,841,900 tags, about 3 in 100,000 runs of 50
ideas have such a pair, and about 3 in 1,000 runs of 500. A tag then names
both ideas, and only the id tells them apart. Standard library only.
"""

import hashlib

_TEMPERAMENTS = tuple("""
able accepting accommodating active adaptable adventurous affable
affectionate agreeable alert altruistic ambitious amenable amiable amicable
amusing analytical animated appreciative approachable ardent artistic
aspiring assertive assured astute attentive authentic avid aware balanced
bashful benevolent bold brave breezy bright brilliant brisk bubbly buoyant
calm candid capable carefree careful caring casual centered charismatic
charitable charming cheerful cheery chipper chirpy civil clever collected
comforting committed compassionate composed confident congenial
conscientious considerate consistent constant constructive contemplative
content contented cooperative cordial courageous courteous creative curious
daring dauntless decent decisive dedicated delightful dependable determined
devoted dignified diligent diplomatic direct discerning disciplined discreet
driven dutiful dynamic eager earnest easygoing efficient eloquent empathetic
encouraging endearing energetic engaging enterprising enthusiastic ethical
evenhanded expressive exuberant faithful fearless flexible focused forgiving
forthright friendly frugal funny gallant generous genial gentle genuine
giving glad gleeful good graceful gracious grateful gregarious grounded
gutsy happy hardworking hardy harmonious heartfelt hearty helpful heroic
hilarious honest honorable hopeful hospitable humane humble humorous
idealistic imaginative impartial inclusive independent industrious ingenious
innovative inquisitive insightful inspired inspiring intelligent interested
intrepid introspective intuitive inventive jaunty jolly jovial joyful joyous
jubilant keen kind kindhearted kindly knowledgeable lenient levelheaded
lighthearted likable lively logical lovable loving loyal mature measured
mellow merciful methodical meticulous mild mindful moderate modest moral
motivated neighborly nice noble nurturing objective obliging observant open
openhearted optimistic orderly organized original outgoing passionate
patient peaceable peaceful peppy perceptive persistent personable persuasive
pioneering placid playful pleasant plucky poised polite positive practical
pragmatic precise principled proactive productive prompt protective prudent
punctual purposeful quiet quirky rational ready reasonable reassuring
receptive refined reflective refreshing relatable relaxed reliable reserved
resilient resolute resourceful respectful responsible responsive restful
satisfied savvy secure selfless sensible sensitive serene serious settled
sincere smart sociable softhearted soothing soulful spirited spontaneous
stable stalwart staunch steadfast steady stoic straightforward studious
supportive sweet sympathetic systematic tactful temperate tenacious tender
tenderhearted thankful thorough thoughtful thrifty tidy tireless tolerant
tranquil true trusting trustworthy trusty truthful unassuming unbiased
undaunted understanding unflappable unhurried unpretentious unruffled
unselfish untroubled unwavering upbeat uplifting upright upstanding valiant
versatile vibrant vigilant vigorous virtuous vivacious warm warmhearted
watchful welcoming whimsical wholehearted wholesome willing wise witty zany
""".split())  # 347 words

_DESCRIPTORS = tuple("""
agate aloe alpine amaranth amaryllis amethyst apple aqua aquamarine arctic
arid ash aspen asphalt aster aubergine aurora autumnal avocado azalea azure
bamboo banana basil bayou beet begonia berry birch blackberry blaze blazing
blizzard blossom blue bluebell blueberry boreal boysenberry braided bramble
brick bristly bubblegum burgundy butter buttercup cactus camellia canopy
cantaloupe canyon carmine carnation carnelian carrot cavern cayenne
celestial cerise cerulean chalk charcoal chartreuse cherry chili chilly
chrome cinder citrine citron citrus claret clementine cloud cloudy clover
coal coastal cobalt comet corn cornflower cosmic cove cranberry crimson
crocus crystal cucumber currant cyan cyclone cypress daffodil dahlia daisy
dandelion dappled dawn dazzling delta denim desert diamond dogwood downy
drifting drizzly dune dusk eclipse eggplant eggshell elderberry ember
emerald eucalyptus evergreen feathery fennel fern fiery fig fire fjord flame
flaming flannel flint flinty fluffy fog foggy forest forsythia frosty frozen
fuchsia furry fuzzy galactic garden gardenia garnet geranium gilded glacial
glacier glassy gleaming glittering glossy glowing gold golden goldenrod
gooseberry granite grape grapefruit graphite grass grassland gray green
guava gunmetal gusty harbor haze hazy heather hibiscus highland hillside
holly huckleberry hyacinth hydrangea ice iceberg icicle icy indigo ink inky
iridescent iris iron island ivy jade jasmine jasper jet jeweled juniper
kelly kelp kumquat lagoon lakeside lapis laurel lava lavender leaf lemon
licorice lightning lilac lime lofty lotus lowland luminous lunar lustrous
magenta magma magnolia maize malachite mango marble marigold maroon marsh
mauve meadow mercury merlot metallic meteor midnight mimosa mint mist misty
monsoon moonlight moonlit moonstone moss mossy mountain mulberry mustard
navy nebula neon nickel nightshade oaken oasis obsidian ocean oceanic onyx
opal orange orchard orchid outback papaya paprika pasture pear pearl pebbled
peony peppermint peridot periwinkle persimmon petunia pewter pine pineapple
pink pistachio platinum plum plush poinsettia polar polished pomegranate
poppy prairie prickly primrose prismatic pumpkin purple quartz quicksilver
quince radiant rainbow rainy raspberry reef rhubarb ridge river riverside
rocky rose rosemary rubbery ruby rust rusty saffron sage sangria sapphire
satin savanna scaly scarlet sea seafoam seashell seaside seaweed shadow
shadowy shaggy shale shamrock sherbet shimmering shining shoreline silky
silver sky slate sleek slender slim smoke smoky snapdragon snow snowdrop
snowy solar sorbet sparkling spearmint speckled spiky spotted sprawling
spruce starlight starlit starry steel stellar steppe sterling stone stony
storm stormy strawberry striped sugarplum summery summit sunbeam sunflower
sunlit sunny sunrise sunset sunshine swirling tall tangerine teal tempest
thistle thunderous tidal timber tin titanium tomato topaz tourmaline
tropical tulip tundra turmeric turquoise twilight typhoon ultramarine valley
velvet verdant vermilion vine violet viridian vivid volcanic watermelon
wetland whirling willow windy wine wintergreen wintry wiry wisteria wooden
woodland woolly woven zinnia
""".split())  # 428 words

_CREATURES = tuple("""
aardvark abalone adder albatross alligator alpaca anchovy anemone angelfish
ant anteater antelope armadillo axolotl badger barracuda bass bat bear bee
beetle bison blackbird bluebird boa bobcat budgie buffalo bull bullfrog
bumblebee butterfly caiman camel canary capybara cardinal caribou carp
cassowary cat caterpillar catfish centipede chameleon cheetah chickadee
chicken chinchilla chipmunk cicada clownfish cobra cod condor coral
cormorant cottontail coyote crab crane crayfish cricket crocodile curlew
cuttlefish deer dolphin dormouse dove dragonfly duck eagle echidna eel egret
elephant elk emu ermine falcon ferret finch firefly flamingo flounder fly
fox gazelle gecko gerbil giraffe goat goldfinch goldfish goose gopher
grasshopper grebe grouper grouse gull guppy haddock halibut hamster hare
harrier hawk hedgehog hen heron herring hornbill hornet horse hummingbird
ibex ibis iguana impala jackdaw jaguar jay jellyfish kangaroo kestrel
kingfisher kite kiwi koala koi kookaburra krill ladybug lamprey lark lemming
leopard lion lionfish lizard llama lobster lorikeet lynx macaw mackerel
magpie mallard mamba manta mantis marlin marmot martin mayfly meerkat
millipede mink minnow mockingbird mongoose moth mouse mussel narwhal
nautilus newt nightingale nuthatch ocelot octopus okapi opossum orca oriole
oryx osprey ostrich otter owl ox panda pangolin panther parakeet parrot
partridge peacock pelican penguin perch pheasant pigeon platypus plover pony
porcupine porpoise possum ptarmigan pufferfish puffin puma python quail
quokka rabbit rattlesnake raven ray reindeer rhea rhino roadrunner robin
rook rooster sailfish salamander salmon sandpiper sardine scallop scarab
seagull seahorse seal shark sheep sidewinder silkworm skylark snail snake
snipe sparrow spider squid squirrel starling stingray stoat stork sturgeon
sunfish swan swift swordfish tadpole tapir tern terrapin tiger tilapia
tortoise toucan turkey turtle viper vole wallaby warbler wasp waxwing weasel
wildcat wolf wolverine woodchuck woodpecker wren yak zebra
""".split())  # 275 words

_LISTS = (_TEMPERAMENTS, _DESCRIPTORS, _CREATURES)

# What a tag looks like: three lowercase words joined by hyphens.
TAG_RE = r"[a-z]+-[a-z]+-[a-z]+"


def idea_tag(idea_id: str | None) -> str:
  """Returns the tag of an idea id (the last part of its resource name).

  Args:
    idea_id: the idea id, a decimal number as text; None or empty for none.

  Returns:
    The tag, or "" for an empty id.
  """
  if not idea_id:
    return ""
  digest = hashlib.sha256(f"idea:{idea_id}".encode("utf-8")).digest()
  words = []
  for position, words_at in enumerate(_LISTS):
    bits = int.from_bytes(digest[position * 4 : position * 4 + 4], "big")
    words.append(words_at[(bits & 0x7FFFFFFF) % len(words_at)])
  return "-".join(words)
